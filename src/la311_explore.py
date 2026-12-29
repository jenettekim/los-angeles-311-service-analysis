"""Generate the exploratory-analysis workbook for the LA 311 project.

Uses the cleaned analytical dataset to produce matched-period demand,
owner, time, geography, and recorded closure-duration summaries for
review and dashboard development.
"""

from pathlib import Path
import sys
import duckdb
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

WORKING_DIR = Path(__file__).resolve().parent
CLEAN_FILE = WORKING_DIR / "Clean" / "MyLA311_Clean_Analytical_V1_2026-12-01.parquet"
ANALYSIS_DIR = WORKING_DIR / "Analysis"
OUT_XLSX = ANALYSIS_DIR / "Los Angeles 311 Initial Exploratory Analysis 2026-12-01.xlsx"

EXPECTED_ROWS = 3_906_758
MATCH_START = "04-01"
MATCH_END = "11-29"

def qpath(p):
    return str(p).replace("'", "''")

def add_title(ws, title, subtitle=""):
    ws["A1"] = title
    ws["A1"].font = Font(size=16, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="17365D")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(italic=True, color="666666")
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=8)

def write_table(ws, row0, headers, rows):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row0, c, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for r_i, row in enumerate(rows, row0 + 1):
        for c_i, value in enumerate(row, 1):
            ws.cell(r_i, c_i, value)
    return row0 + len(rows)

def autosize(ws, limit=36):
    for col in range(1, ws.max_column + 1):
        letter = get_column_letter(col)
        best = 10
        for cell in ws[letter]:
            best = max(best, len("" if cell.value is None else str(cell.value)) + 2)
        ws.column_dimensions[letter].width = min(best, limit)

def style_sheet(ws):
    ws.sheet_view.showGridLines = False
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is not None:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    autosize(ws)

def main():
    if not CLEAN_FILE.exists():
        raise FileNotFoundError(f"Missing clean dataset: {CLEAN_FILE}")

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    clean = qpath(CLEAN_FILE)

    n = con.execute(f"SELECT COUNT(*) FROM read_parquet('{clean}')").fetchone()[0]
    if n != EXPECTED_ROWS:
        raise ValueError(f"Expected {EXPECTED_ROWS:,} rows, found {n:,}")

    con.execute(f"""
        CREATE TEMP VIEW a AS
        SELECT *,
               CAST(created_ts AS DATE) AS created_date,
               strftime(created_ts, '%Y-%m') AS year_month,
               strftime(created_ts, '%m-%d') AS month_day,
               CASE WHEN strftime(created_ts, '%m-%d') BETWEEN '{MATCH_START}' AND '{MATCH_END}'
                    THEN TRUE ELSE FALSE END AS matched_period_flag
        FROM read_parquet('{clean}')
        WHERE system_period_eligible = TRUE
    """)

    overview = con.execute("""
        SELECT source_year,
               COUNT(*) AS cases,
               COUNT(DISTINCT type) AS request_types,
               COUNT(DISTINCT standardized_owner) AS standardized_owners,
               SUM(CASE WHEN point_map_eligible THEN 1 ELSE 0 END) AS point_map_eligible_cases,
               SUM(CASE WHEN closure_duration_days IS NOT NULL THEN 1 ELSE 0 END) AS valid_closure_duration_cases
        FROM a
        GROUP BY source_year
        ORDER BY source_year
    """).fetchall()

    matched = con.execute("""
        SELECT source_year, COUNT(*) AS cases
        FROM a
        WHERE matched_period_flag
        GROUP BY source_year
        ORDER BY source_year
    """).fetchall()

    requesttype = con.execute("""
        WITH x AS (
            SELECT type AS request_type,
                   SUM(CASE WHEN source_year='2025' THEN 1 ELSE 0 END) AS c25,
                   SUM(CASE WHEN source_year='2026' THEN 1 ELSE 0 END) AS c26
            FROM a
            WHERE matched_period_flag
            GROUP BY type
        )
        SELECT request_type, c25, c26, c25+c26 AS combined_cases
        FROM x
        ORDER BY combined_cases DESC
        LIMIT 25
    """).fetchall()

    owners = con.execute("""
        WITH x AS (
            SELECT standardized_owner,
                   SUM(CASE WHEN source_year='2025' THEN 1 ELSE 0 END) AS c25,
                   SUM(CASE WHEN source_year='2026' THEN 1 ELSE 0 END) AS c26
            FROM a
            WHERE matched_period_flag
              AND standardized_owner IS NOT NULL
            GROUP BY standardized_owner
        )
        SELECT standardized_owner, c25, c26, c25+c26 AS combined_cases
        FROM x
        ORDER BY combined_cases DESC
        LIMIT 25
    """).fetchall()

    monthly = con.execute("""
        SELECT source_year, year_month, COUNT(*) AS cases
        FROM a
        GROUP BY source_year, year_month
        ORDER BY year_month, source_year
    """).fetchall()

    districts = con.execute("""
        WITH x AS (
            SELECT locator_council_district AS council_district,
                   SUM(CASE WHEN source_year='2025' THEN 1 ELSE 0 END) AS c25,
                   SUM(CASE WHEN source_year='2026' THEN 1 ELSE 0 END) AS c26
            FROM a
            WHERE matched_period_flag
              AND locator_council_district IS NOT NULL
              AND trim(locator_council_district) <> ''
            GROUP BY locator_council_district
        )
        SELECT council_district, c25, c26, c25+c26 AS combined_cases
        FROM x
        ORDER BY combined_cases DESC
    """).fetchall()

    closure_req = con.execute("""
        WITH x AS (
            SELECT type AS request_type, source_year,
                   COUNT(*) FILTER (WHERE closure_duration_days IS NOT NULL) AS valid_n,
                   median(closure_duration_days) FILTER (WHERE closure_duration_days IS NOT NULL) AS median_days,
                   avg(closure_duration_days) FILTER (WHERE closure_duration_days IS NOT NULL) AS avg_days
            FROM a
            WHERE matched_period_flag
              AND requesttype_closure_eligibility='SUITABLE'
            GROUP BY type, source_year
        ),
        p AS (
            SELECT request_type,
                   MAX(CASE WHEN source_year='2025' THEN valid_n END) AS n25,
                   MAX(CASE WHEN source_year='2025' THEN median_days END) AS med25,
                   MAX(CASE WHEN source_year='2025' THEN avg_days END) AS avg25,
                   MAX(CASE WHEN source_year='2026' THEN valid_n END) AS n26,
                   MAX(CASE WHEN source_year='2026' THEN median_days END) AS med26,
                   MAX(CASE WHEN source_year='2026' THEN avg_days END) AS avg26
            FROM x GROUP BY request_type
        )
        SELECT * FROM p
        WHERE n25 >= 500 AND n26 >= 500
        ORDER BY (med26-med25) DESC
        LIMIT 25
    """).fetchall()

    closure_owner = con.execute("""
        WITH x AS (
            SELECT standardized_owner, source_year,
                   COUNT(*) FILTER (WHERE closure_duration_days IS NOT NULL) AS valid_n,
                   median(closure_duration_days) FILTER (WHERE closure_duration_days IS NOT NULL) AS median_days,
                   avg(closure_duration_days) FILTER (WHERE closure_duration_days IS NOT NULL) AS avg_days
            FROM a
            WHERE matched_period_flag
              AND owner_longitudinal_eligible=TRUE
              AND owner_closure_eligibility='SUITABLE'
            GROUP BY standardized_owner, source_year
        ),
        p AS (
            SELECT standardized_owner,
                   MAX(CASE WHEN source_year='2025' THEN valid_n END) AS n25,
                   MAX(CASE WHEN source_year='2025' THEN median_days END) AS med25,
                   MAX(CASE WHEN source_year='2025' THEN avg_days END) AS avg25,
                   MAX(CASE WHEN source_year='2026' THEN valid_n END) AS n26,
                   MAX(CASE WHEN source_year='2026' THEN median_days END) AS med26,
                   MAX(CASE WHEN source_year='2026' THEN avg_days END) AS avg26
            FROM x GROUP BY standardized_owner
        )
        SELECT * FROM p
        WHERE n25 >= 500 AND n26 >= 500
        ORDER BY (med26-med25) DESC
        LIMIT 25
    """).fetchall()

    wb = Workbook()

    ws = wb.active
    ws.title = "Overview"
    add_title(ws, "Los Angeles 311 Initial Exploratory Analysis",
              "V1 from Clean Analytical Dataset V1 | matched cross-year period: Apr 1-Nov 29")
    ws["A4"] = "Source / methodology note"
    ws["A4"].font = Font(bold=True)
    ws["B4"] = ("City of Los Angeles MyLA311 datasets 73a2-6ar5 and 2cy6-i7zn; "
                "cross-year comparisons use matched Apr 1-Nov 29 dates under R-11.")
    write_table(ws, 6,
                ["Source Year","Cases","Request Types","Standardized Owners",
                 "Point-map Eligible","Valid Closure Durations"],
                overview)
    write_table(ws, 11, ["Source Year","Matched-period Cases"], matched)

    ws = wb.create_sheet("Demand - RequestType")
    add_title(ws, "Demand Overview - RequestType", "Top 25 by combined matched-period volume")
    rows = [[rt,c25,c26,comb,c26-c25,None] for rt,c25,c26,comb in requesttype]
    end = write_table(ws, 4,
                      ["Request Type","2025 Cases","2026 Cases","Combined Cases",
                       "2026 vs 2025 Change","2026 vs 2025 %"], rows)
    for r in range(5, end+1):
        ws.cell(r, 6, f'=IF(B{r}=0,"",E{r}/B{r})')
        ws.cell(r, 6).number_format = "0.0%"

    ws = wb.create_sheet("Demand - Owner")
    add_title(ws, "Demand Overview - Standardized Owner", "Top 25 by combined matched-period volume")
    rows = [[o,c25,c26,comb,c26-c25,None] for o,c25,c26,comb in owners]
    end = write_table(ws, 4,
                      ["Standardized Owner","2025 Cases","2026 Cases","Combined Cases",
                       "2026 vs 2025 Change","2026 vs 2025 %"], rows)
    for r in range(5, end+1):
        ws.cell(r, 6, f'=IF(B{r}=0,"",E{r}/B{r})')
        ws.cell(r, 6).number_format = "0.0%"

    ws = wb.create_sheet("Time - Monthly")
    add_title(ws, "Monthly Demand Pattern",
              "Full available modernized-system period; do not interpret unequal exposure as equivalent full years")
    write_table(ws, 4, ["Source Year","Year-Month","Cases"], monthly)

    ws = wb.create_sheet("Geography - Council District")
    add_title(ws, "Geographic Concentration - Council District",
              "Matched Apr 1-Nov 29; missing districts excluded from this table only")
    rows = [[d,c25,c26,comb,c26-c25,None] for d,c25,c26,comb in districts]
    end = write_table(ws, 4,
                      ["Council District","2025 Cases","2026 Cases","Combined Cases",
                       "2026 vs 2025 Change","2026 vs 2025 %"], rows)
    for r in range(5, end+1):
        ws.cell(r, 6, f'=IF(B{r}=0,"",E{r}/B{r})')
        ws.cell(r, 6).number_format = "0.0%"

    ws = wb.create_sheet("Closure - RequestType")
    add_title(ws, "Recorded Closure Duration - Request Type",
              "Only SUITABLE R-07 groups; at least 500 valid durations per year; matched period")
    rows = [[rt,n25,med25,avg25,n26,med26,avg26,None]
            for rt,n25,med25,avg25,n26,med26,avg26 in closure_req]
    end = write_table(ws, 4,
                      ["Request Type","N 2025","Median Days 2025","Avg Days 2025",
                       "N 2026","Median Days 2026","Avg Days 2026","Median Change Days"], rows)
    for r in range(5, end+1):
        ws.cell(r, 8, f"=F{r}-C{r}")
        ws.cell(r, 8).number_format = "0.00"

    ws = wb.create_sheet("Closure - Owner")
    add_title(ws, "Recorded Closure Duration - Standardized Owner",
              "Only harmonized + SUITABLE R-06/R-07 groups; at least 500 valid durations per year")
    rows = [[o,n25,med25,avg25,n26,med26,avg26,None]
            for o,n25,med25,avg25,n26,med26,avg26 in closure_owner]
    end = write_table(ws, 4,
                      ["Standardized Owner","N 2025","Median Days 2025","Avg Days 2025",
                       "N 2026","Median Days 2026","Avg Days 2026","Median Change Days"], rows)
    for r in range(5, end+1):
        ws.cell(r, 8, f"=F{r}-C{r}")
        ws.cell(r, 8).number_format = "0.00"

    ws = wb.create_sheet("Preliminary Shortlist")
    add_title(ws, "Preliminary Finding Shortlist",
              "Candidate patterns for review; not final claims")
    shortlist = [
        ["Category","Candidate pattern","Why it may matter","Validation before final claim"],
        ["Demand","Largest RequestTypes and matched-period changes",
         "High-volume or changing categories may warrant review.",
         "Confirm category meaning and reporting/process changes."],
        ["Owner","Largest standardized Owners and matched-period changes",
         "May identify units carrying recurring demand.",
         "Use harmonized Owners only; inspect remaining unmapped exceptions."],
        ["Time","Monthly peaks and recurring seasonal patterns",
         "May identify predictable periods of elevated demand.",
         "Do not treat incomplete periods as full-month/full-year equivalents."],
        ["Geography","Highest-volume Council Districts and matched-period changes",
         "May identify recurring geographic concentrations.",
         "Counts are not population-adjusted demand rates."],
        ["Closure","Material median-duration changes among eligible groups",
         "May identify categories or Owners warranting process review.",
         "Do not infer cause, staffing deficiency, or service quality."],
    ]
    write_table(ws, 4, shortlist[0], shortlist[1:])

    ws = wb.create_sheet("Methods & Rules")
    add_title(ws, "Methods and Analytical Controls", "Rules applied to Exploratory Analysis V1")
    methods = [
        ["Rule / Control","Application"],
        ["R-02","Modernized-system records only."],
        ["R-03","Source-year and extraction metadata preserved in Clean V1."],
        ["R-06","Owner analysis uses standardized_owner; Owner closure requires longitudinal eligibility."],
        ["R-07","Closure comparisons use SUITABLE groups only; minimum 500 valid durations/year added for stability."],
        ["R-08","Point QA remains available; this workbook uses Council District rather than point maps."],
        ["R-09","Council District approved for aggregation; missing values excluded only from that table."],
        ["R-10","Composite Location not used as canonical cross-year geography."],
        ["R-11","Cross-year comparisons use matched Apr 1-Nov 29 periods."],
        ["R-12","V1 evidence should be versioned if methodology changes."],
        ["Limitation","311 counts reflect reporting and administrative processes, not underlying service need."],
    ]
    write_table(ws, 4, methods[0], methods[1:])

    for ws in wb.worksheets:
        style_sheet(ws)

    wb.save(OUT_XLSX)

    print("Los Angeles 311 exploratory analysis build")
    print(f"Input rows verified: {n:,}")
    print("Matched period: Apr 1-Nov 29 in each year")
    print(f"Saved workbook: {OUT_XLSX}")
    print("EXPLORATORY ANALYSIS BUILD SUCCESS")

if __name__ == "__main__":
    main()
