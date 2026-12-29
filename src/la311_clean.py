"""Create the cleaned analytical dataset and QA outputs for LA 311.

Applies owner harmonization, temporal and geographic QA flags, closure
duration calculations, eligibility rules, and audit outputs while
preserving all source rows.
"""

from pathlib import Path
from datetime import datetime
import csv
import sys

try:
    import duckdb
except ImportError:
    print("DuckDB is not installed.")
    print("Run: python -m pip install duckdb")
    sys.exit(1)

try:
    from openpyxl import load_workbook
except ImportError:
    print("openpyxl is not installed.")
    print("Run: python -m pip install openpyxl")
    sys.exit(1)

WORKING_DIR = Path(__file__).resolve().parent
PROJECT_DIR = WORKING_DIR.parent
STAGING_DIR = WORKING_DIR / "Staging"
CLEAN_DIR = WORKING_DIR / "Clean"

STAGING_FILE = STAGING_DIR / "MyLA311_Combined_Staging_V1_2026-12-01.parquet"
CROSSWALK_FILE = WORKING_DIR / "Los Angeles 311 Owner Harmonization Crosswalk 2026-11-28.xlsx"

OUT_CLEAN = CLEAN_DIR / "MyLA311_Clean_Analytical_V1_2026-12-01.parquet"
OUT_QA = CLEAN_DIR / "MyLA311_Clean_Analytical_V1_QA_2026-12-01.csv"
OUT_REQ = CLEAN_DIR / "MyLA311_Closure_Eligibility_by_RequestType_2026-12-01.csv"
OUT_OWNER = CLEAN_DIR / "MyLA311_Closure_Eligibility_by_Owner_2026-12-01.csv"
TRANSFORM_LOG = WORKING_DIR / "LA311_Transformation_Log.csv"

EXPECTED_ROWS = 3_906_758

def qpath(path: Path) -> str:
    return str(path).replace("'", "''")

def blankish_sql(col: str) -> str:
    return f"({col} IS NULL OR trim({col}) = '')"

def load_owner_crosswalk(con):
    wb = load_workbook(CROSSWALK_FILE, read_only=True, data_only=True)
    ws = wb["Crosswalk"]
    ws.reset_dimensions()

    header = None
    rows = []
    for row in ws.iter_rows(values_only=True):
        vals = list(row)
        if vals and vals[0] == "Raw Owner Label":
            header = vals
            continue
        if header is None or not vals or vals[0] is None:
            continue
        d = dict(zip(header, vals))
        rows.append((
            "" if d.get("Raw Owner Label") is None else str(d.get("Raw Owner Label")),
            "" if d.get("Standardized Owner") is None else str(d.get("Standardized Owner")),
            "" if d.get("Classification") is None else str(d.get("Classification")),
            "" if d.get("Mapping Status") is None else str(d.get("Mapping Status")),
            "" if d.get("Longitudinal Owner Analysis") is None else str(d.get("Longitudinal Owner Analysis")),
        ))
    wb.close()

    con.execute("""
        CREATE TEMP TABLE owner_xwalk (
            raw_owner VARCHAR,
            standardized_owner VARCHAR,
            owner_classification VARCHAR,
            mapping_status VARCHAR,
            longitudinal_owner_analysis VARCHAR
        )
    """)
    con.executemany("INSERT INTO owner_xwalk VALUES (?, ?, ?, ?, ?)", rows)
    return len(rows)

def append_transform_log(status, started, finished, rows_out="", notes=""):
    exists = TRANSFORM_LOG.exists()
    with TRANSFORM_LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow([
                "run_id","step","started_at","finished_at","input_file","output_file",
                "rows_output","status","rule_refs","notes"
            ])
        w.writerow([
            started.strftime("%Y-%m-%d_%H%M%S"),
            "clean_analytical_v1",
            started.isoformat(timespec="seconds"),
            finished.isoformat(timespec="seconds"),
            STAGING_FILE.name,
            OUT_CLEAN.name,
            rows_out,
            status,
            "R-02;R-03;R-06;R-07;R-08;R-09;R-10;R-11;R-12",
            notes
        ])

def main():
    started = datetime.now()
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    if not STAGING_FILE.exists():
        raise FileNotFoundError(f"Missing staging file: {STAGING_FILE}")
    if not CROSSWALK_FILE.exists():
        raise FileNotFoundError(f"Missing Owner crosswalk: {CROSSWALK_FILE}")

    print("Los Angeles 311 clean analytical build - V1")
    print("Rules: R-02, R-03, R-06, R-07, R-08, R-09, R-10, R-11, R-12")
    print()

    con = duckdb.connect(database=":memory:")
    xwalk_rows = load_owner_crosswalk(con)
    print(f"Owner crosswalk rows loaded: {xwalk_rows:,}")

    staging = qpath(STAGING_FILE)
    clean = qpath(OUT_CLEAN)
    req_out = qpath(OUT_REQ)
    owner_out = qpath(OUT_OWNER)

    staging_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{staging}')").fetchone()[0]
    print(f"Staging rows found: {staging_rows:,}")
    if staging_rows != EXPECTED_ROWS:
        raise ValueError(f"Expected {EXPECTED_ROWS:,} staging rows, found {staging_rows:,}.")

    # Build typed/flagged base view while preserving every original staging column.
    con.execute(f"""
        CREATE TEMP VIEW base AS
        SELECT
            s.*,
            try_cast(s.createddate AS TIMESTAMP) AS created_ts,
            try_cast(s.closeddate AS TIMESTAMP) AS closed_ts,
            try_cast(s.geolocation__latitude__s AS DOUBLE) AS latitude_num,
            try_cast(s.geolocation__longitude__s AS DOUBLE) AS longitude_num,

            CASE
                WHEN try_cast(s.createddate AS TIMESTAMP) >= TIMESTAMP '2025-03-28 00:00:00'
                THEN TRUE ELSE FALSE
            END AS system_period_eligible,

            {blankish_sql("s.zipcode__c")} AS zip_missing_flag,
            {blankish_sql("s.locator_council_district")} AS council_district_missing_flag,
            {blankish_sql("s.locator_sr_neigborhood_council_1")} AS neighborhood_council_missing_flag,

            CASE
                WHEN try_cast(s.geolocation__latitude__s AS DOUBLE) IS NULL
                  OR try_cast(s.geolocation__longitude__s AS DOUBLE) IS NULL
                THEN TRUE ELSE FALSE
            END AS coordinate_missing_flag,

            CASE
                WHEN try_cast(s.geolocation__latitude__s AS DOUBLE) IS NULL
                  OR try_cast(s.geolocation__longitude__s AS DOUBLE) IS NULL
                THEN 'MISSING'
                WHEN try_cast(s.geolocation__latitude__s AS DOUBLE) < 33
                  OR try_cast(s.geolocation__latitude__s AS DOUBLE) > 35
                  OR try_cast(s.geolocation__longitude__s AS DOUBLE) < -119
                  OR try_cast(s.geolocation__longitude__s AS DOUBLE) > -117
                THEN 'PLAUSIBILITY_EXCEPTION'
                ELSE 'VALID'
            END AS coordinate_qa_status,

            CASE
                WHEN try_cast(s.geolocation__latitude__s AS DOUBLE) BETWEEN 33 AND 35
                 AND try_cast(s.geolocation__longitude__s AS DOUBLE) BETWEEN -119 AND -117
                THEN TRUE ELSE FALSE
            END AS point_map_eligible,

            CASE WHEN {blankish_sql("s.closeddate")} THEN FALSE ELSE TRUE END AS closeddate_present_flag,

            CASE
                WHEN try_cast(s.createddate AS TIMESTAMP) IS NOT NULL
                 AND try_cast(s.closeddate AS TIMESTAMP) IS NOT NULL
                 AND try_cast(s.closeddate AS TIMESTAMP) < try_cast(s.createddate AS TIMESTAMP)
                THEN TRUE ELSE FALSE
            END AS negative_closure_duration_flag,

            CASE
                WHEN try_cast(s.createddate AS TIMESTAMP) IS NOT NULL
                 AND try_cast(s.closeddate AS TIMESTAMP) IS NOT NULL
                 AND try_cast(s.closeddate AS TIMESTAMP) >= try_cast(s.createddate AS TIMESTAMP)
                THEN date_diff('second',
                        try_cast(s.createddate AS TIMESTAMP),
                        try_cast(s.closeddate AS TIMESTAMP)) / 3600.0
                ELSE NULL
            END AS closure_duration_hours,

            CASE
                WHEN try_cast(s.createddate AS TIMESTAMP) IS NOT NULL
                 AND try_cast(s.closeddate AS TIMESTAMP) IS NOT NULL
                 AND try_cast(s.closeddate AS TIMESTAMP) >= try_cast(s.createddate AS TIMESTAMP)
                THEN date_diff('second',
                        try_cast(s.createddate AS TIMESTAMP),
                        try_cast(s.closeddate AS TIMESTAMP)) / 86400.0
                ELSE NULL
            END AS closure_duration_days,

            CASE
                WHEN x.mapping_status = 'Approved V1' THEN x.standardized_owner
                ELSE s.department_name__c
            END AS standardized_owner,

            COALESCE(x.owner_classification, 'Not in V1 crosswalk') AS owner_classification,
            COALESCE(x.mapping_status, 'Not in V1 crosswalk') AS owner_mapping_status,
            COALESCE(x.longitudinal_owner_analysis, 'No - review required') AS longitudinal_owner_analysis,

            CASE
                WHEN x.mapping_status = 'Approved V1'
                 AND x.longitudinal_owner_analysis LIKE 'Yes%'
                THEN TRUE ELSE FALSE
            END AS owner_longitudinal_eligible

        FROM read_parquet('{staging}') s
        LEFT JOIN owner_xwalk x
          ON s.department_name__c = x.raw_owner
    """)

    # RequestType closure completeness across both source years.
    con.execute("""
        CREATE TEMP TABLE requesttype_closure AS
        SELECT
            type AS request_type,
            SUM(CASE WHEN source_year='2025' THEN 1 ELSE 0 END) AS total_2025,
            SUM(CASE WHEN source_year='2025' AND closed_ts IS NOT NULL THEN 1 ELSE 0 END) AS closed_2025,
            SUM(CASE WHEN source_year='2026' THEN 1 ELSE 0 END) AS total_2026,
            SUM(CASE WHEN source_year='2026' AND closed_ts IS NOT NULL THEN 1 ELSE 0 END) AS closed_2026
        FROM base
        GROUP BY type
    """)

    con.execute("""
        ALTER TABLE requesttype_closure ADD COLUMN rate_2025 DOUBLE;
        ALTER TABLE requesttype_closure ADD COLUMN rate_2026 DOUBLE;
        ALTER TABLE requesttype_closure ADD COLUMN closure_eligibility VARCHAR;
        UPDATE requesttype_closure
        SET
            rate_2025 = CASE WHEN total_2025 > 0 THEN closed_2025::DOUBLE / total_2025 ELSE NULL END,
            rate_2026 = CASE WHEN total_2026 > 0 THEN closed_2026::DOUBLE / total_2026 ELSE NULL END;
        UPDATE requesttype_closure
        SET closure_eligibility =
            CASE
                WHEN rate_2025 >= 0.90 AND rate_2026 >= 0.90 THEN 'SUITABLE'
                WHEN rate_2025 >= 0.75 AND rate_2026 >= 0.75 THEN 'CAUTION'
                ELSE 'INVESTIGATE_EXCLUDE'
            END;
    """)

    # Owner closure completeness only for owner labels approved for longitudinal use.
    con.execute("""
        CREATE TEMP TABLE owner_closure AS
        SELECT
            standardized_owner,
            SUM(CASE WHEN source_year='2025' THEN 1 ELSE 0 END) AS total_2025,
            SUM(CASE WHEN source_year='2025' AND closed_ts IS NOT NULL THEN 1 ELSE 0 END) AS closed_2025,
            SUM(CASE WHEN source_year='2026' THEN 1 ELSE 0 END) AS total_2026,
            SUM(CASE WHEN source_year='2026' AND closed_ts IS NOT NULL THEN 1 ELSE 0 END) AS closed_2026
        FROM base
        WHERE owner_longitudinal_eligible = TRUE
        GROUP BY standardized_owner
    """)

    con.execute("""
        ALTER TABLE owner_closure ADD COLUMN rate_2025 DOUBLE;
        ALTER TABLE owner_closure ADD COLUMN rate_2026 DOUBLE;
        ALTER TABLE owner_closure ADD COLUMN closure_eligibility VARCHAR;
        UPDATE owner_closure
        SET
            rate_2025 = CASE WHEN total_2025 > 0 THEN closed_2025::DOUBLE / total_2025 ELSE NULL END,
            rate_2026 = CASE WHEN total_2026 > 0 THEN closed_2026::DOUBLE / total_2026 ELSE NULL END;
        UPDATE owner_closure
        SET closure_eligibility =
            CASE
                WHEN total_2025 = 0 OR total_2026 = 0 THEN 'INVESTIGATE_EXCLUDE'
                WHEN rate_2025 >= 0.90 AND rate_2026 >= 0.90 THEN 'SUITABLE'
                WHEN rate_2025 >= 0.75 AND rate_2026 >= 0.75 THEN 'CAUTION'
                ELSE 'INVESTIGATE_EXCLUDE'
            END;
    """)

    # Export detailed eligibility tables.
    con.execute(f"""
        COPY (
            SELECT * FROM requesttype_closure ORDER BY request_type
        ) TO '{req_out}' (HEADER, DELIMITER ',')
    """)
    con.execute(f"""
        COPY (
            SELECT * FROM owner_closure ORDER BY standardized_owner
        ) TO '{owner_out}' (HEADER, DELIMITER ',')
    """)

    # Build final cleaned analytical dataset.
    con.execute(f"""
        COPY (
            SELECT
                b.*,
                r.rate_2025 AS requesttype_closeddate_rate_2025,
                r.rate_2026 AS requesttype_closeddate_rate_2026,
                r.closure_eligibility AS requesttype_closure_eligibility,
                CASE
                    WHEN b.owner_longitudinal_eligible = FALSE THEN 'INELIGIBLE_OWNER_MAPPING'
                    ELSE o.closure_eligibility
                END AS owner_closure_eligibility,
                o.rate_2025 AS owner_closeddate_rate_2025,
                o.rate_2026 AS owner_closeddate_rate_2026,

                b.system_period_eligible AS first_scope_record_flag

            FROM base b
            LEFT JOIN requesttype_closure r
              ON b.type IS NOT DISTINCT FROM r.request_type
            LEFT JOIN owner_closure o
              ON b.standardized_owner IS NOT DISTINCT FROM o.standardized_owner
        )
        TO '{clean}'
        (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    clean_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{clean}')").fetchone()[0]
    if clean_rows != EXPECTED_ROWS:
        raise ValueError(f"Clean row count mismatch: expected {EXPECTED_ROWS:,}, found {clean_rows:,}")

    qa = con.execute(f"""
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN system_period_eligible THEN 1 ELSE 0 END) AS system_period_eligible_rows,
            SUM(CASE WHEN coordinate_qa_status='VALID' THEN 1 ELSE 0 END) AS valid_coordinate_rows,
            SUM(CASE WHEN coordinate_qa_status='MISSING' THEN 1 ELSE 0 END) AS missing_coordinate_rows,
            SUM(CASE WHEN coordinate_qa_status='PLAUSIBILITY_EXCEPTION' THEN 1 ELSE 0 END) AS coordinate_exception_rows,
            SUM(CASE WHEN zip_missing_flag THEN 1 ELSE 0 END) AS zip_missing_rows,
            SUM(CASE WHEN council_district_missing_flag THEN 1 ELSE 0 END) AS council_district_missing_rows,
            SUM(CASE WHEN neighborhood_council_missing_flag THEN 1 ELSE 0 END) AS neighborhood_council_missing_rows,
            SUM(CASE WHEN owner_longitudinal_eligible THEN 1 ELSE 0 END) AS owner_longitudinal_eligible_rows,
            SUM(CASE WHEN owner_mapping_status='Not in V1 crosswalk' THEN 1 ELSE 0 END) AS owner_not_in_crosswalk_rows,
            SUM(CASE WHEN negative_closure_duration_flag THEN 1 ELSE 0 END) AS negative_closure_duration_rows,
            SUM(CASE WHEN closure_duration_hours IS NOT NULL THEN 1 ELSE 0 END) AS valid_closure_duration_rows
        FROM read_parquet('{clean}')
    """).fetchone()

    qa_names = [
        "total_rows",
        "system_period_eligible_rows",
        "valid_coordinate_rows",
        "missing_coordinate_rows",
        "coordinate_exception_rows",
        "zip_missing_rows",
        "council_district_missing_rows",
        "neighborhood_council_missing_rows",
        "owner_longitudinal_eligible_rows",
        "owner_not_in_crosswalk_rows",
        "negative_closure_duration_rows",
        "valid_closure_duration_rows",
    ]

    with OUT_QA.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["check", "value", "status_or_note", "rule_refs"])
        for name, value in zip(qa_names, qa):
            note = "INFO"
            if name == "total_rows":
                note = "PASS" if value == EXPECTED_ROWS else "FAIL"
            elif name == "negative_closure_duration_rows":
                note = "REVIEW" if value else "PASS"
            elif name == "coordinate_exception_rows":
                note = "FLAGGED_NOT_DELETED"
            elif name == "owner_not_in_crosswalk_rows":
                note = "REVIEW_NEW_LABELS_IF_NONZERO"
            w.writerow([name, value, note, "R-02;R-06;R-07;R-08;R-09;R-11"])
        w.writerow(["raw_composite_location_policy", "Excluded as canonical cross-year mapping field", "CONTROL", "R-10"])
        w.writerow(["source_metadata_preserved", "Yes", "PASS", "R-03"])
        w.writerow(["rows_removed_globally", 0, "PASS", "R-08;R-12"])

    finished = datetime.now()
    append_transform_log("SUCCESS", started, finished, clean_rows, "Clean Analytical Dataset V1 built; no global row deletion.")
    print()
    print(f"Saved clean dataset:       {OUT_CLEAN}")
    print(f"Saved QA audit:            {OUT_QA}")
    print(f"Saved RequestType table:   {OUT_REQ}")
    print(f"Saved Owner table:         {OUT_OWNER}")
    print(f"Transformation log:        {TRANSFORM_LOG}")
    print(f"Rows preserved:            {clean_rows:,}")
    print()
    print("CLEAN ANALYTICAL BUILD SUCCESS")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        finished = datetime.now()
        try:
            append_transform_log("FAILED", finished, finished, "", str(exc))
        except Exception:
            pass
        print()
        print("CLEAN ANALYTICAL BUILD FAILED")
        print(str(exc))
        raise
