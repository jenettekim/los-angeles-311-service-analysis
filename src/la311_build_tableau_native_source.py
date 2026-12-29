"""Build and verify the Tableau-ready source for the LA 311 dashboard.

Selects dashboard fields from the cleaned analytical dataset, derives
matched-period date fields, writes a CSV source, and validates key row
counts used in the published visualization.
"""

from pathlib import Path
import duckdb

# Snapshot-specific row count for the validated Clean Analytical Dataset V1.
EXPECTED_ROWS = 3_906_758
SOURCE_NAME = "MyLA311_Clean_Analytical_V1_2026-12-01.parquet"
OUTPUT_NAME = "MyLA311_Tableau_Native_Source_V1_2026-12-04.csv"

WORKING_DIR = Path(__file__).resolve().parent
source = WORKING_DIR / "Clean" / SOURCE_NAME
tableau_dir = WORKING_DIR / "Tableau"
output = tableau_dir / OUTPUT_NAME

print("LA311 Tableau native-source CSV build")
print(f"Source: {source}")
print(f"Output: {output}")

if not source.exists():
    raise SystemExit(f"ERROR: Source Parquet not found: {source}")

tableau_dir.mkdir(parents=True, exist_ok=True)
con = duckdb.connect()

schema_rows = con.execute(
    "DESCRIBE SELECT * FROM read_parquet(?)", [str(source)]
).fetchall()
columns = [r[0] for r in schema_rows]
lower_map = {c.lower(): c for c in columns}

core = [
    "casenumber",
    "created_ts",
    "source_year",
    "type",
    "standardized_owner",
    "status",
    "locator_council_district",
    "latitude_num",
    "longitude_num",
    "closure_duration_days",
    "closure_duration_hours",
    "system_period_eligible",
    "coordinate_qa_status",
    "zip_missing_flag",
    "council_district_missing_flag",
]

missing_core = [c for c in core if c.lower() not in lower_map]
if missing_core:
    raise SystemExit(
        "ERROR: Required dashboard fields are missing: " + ", ".join(missing_core)
    )

selected = [lower_map[c.lower()] for c in core]

optional_patterns = [
    "closure_eligibility",
    "closeddate_rate",
    "owner_longitudinal",
    "first_scope_record",
    "neighborhood_council_missing",
]
for c in columns:
    lc = c.lower()
    if any(p in lc for p in optional_patterns) and c not in selected:
        selected.append(c)

def qident(name):
    return '"' + name.replace('"', '""') + '"'

select_exprs = [qident(c) for c in selected]
created = qident(lower_map["created_ts"])

select_exprs += [
    f"CAST({created} AS DATE) AS created_date",
    f"EXTRACT(YEAR FROM {created})::INTEGER AS created_year",
    f"EXTRACT(MONTH FROM {created})::INTEGER AS created_month_number",
    f"strftime({created}, '%Y-%m') AS created_year_month",
    f"""CASE
        WHEN EXTRACT(YEAR FROM {created}) IN (2025, 2026)
         AND CAST({created} AS DATE) >= make_date(EXTRACT(YEAR FROM {created})::INTEGER, 4, 1)
         AND CAST({created} AS DATE) <= make_date(EXTRACT(YEAR FROM {created})::INTEGER, 11, 29)
        THEN 'Matched Period'
        ELSE 'Outside Matched Period'
       END AS matched_period_flag_source"""
]

row_count = con.execute(
    "SELECT COUNT(*) FROM read_parquet(?)", [str(source)]
).fetchone()[0]
print(f"Source rows verified: {row_count:,}")

if row_count != EXPECTED_ROWS:
    raise SystemExit(
        f"ERROR: Source has {row_count:,} rows; expected {EXPECTED_ROWS:,}."
    )

if output.exists():
    output.unlink()

copy_sql = (
    "COPY (SELECT "
    + ", ".join(select_exprs)
    + " FROM read_parquet(?)) TO ? "
      "(FORMAT CSV, HEADER TRUE, DELIMITER ',', QUOTE '\"', ESCAPE '\"', NULL '')"
)
con.execute(copy_sql, [str(source), str(output)])

csv_rows = con.execute(
    "SELECT COUNT(*) FROM read_csv_auto(?, header=true, sample_size=100000)",
    [str(output)],
).fetchone()[0]
print(f"CSV rows verified: {csv_rows:,}")

if csv_rows != EXPECTED_ROWS:
    raise SystemExit(
        f"ERROR: Output CSV has {csv_rows:,} rows; expected {EXPECTED_ROWS:,}."
    )

matched = con.execute(
    """
    SELECT source_year, COUNT(*) AS n
    FROM read_csv_auto(?, header=true, sample_size=100000)
    WHERE matched_period_flag_source = 'Matched Period'
    GROUP BY source_year
    ORDER BY source_year
    """,
    [str(output)],
).fetchall()

print("Matched-period verification:")
for year, n in matched:
    print(f"  {year}: {n:,}")

expected = {2025: 1_528_554, 2026: 1_574_969}
got = {int(year): int(n) for year, n in matched}

if got != expected:
    raise SystemExit(
        f"ERROR: Matched-period counts differ. Got {got}; expected {expected}."
    )

print(f"Selected source fields: {len(selected)}")
print(f"CSV size: {output.stat().st_size / (1024**2):,.1f} MB")
print("")
print("TABLEAU NATIVE SOURCE BUILD SUCCESS")
