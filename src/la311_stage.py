"""Build the combined staging dataset for the Los Angeles 311 analysis.

Combines the validated 2025 and 2026 raw extracts, preserves source
metadata, verifies snapshot-specific row counts, and writes a compressed
Parquet staging file plus an audit summary.
"""

from pathlib import Path
import sys
import csv
import re

try:
    import duckdb
except ImportError:
    print("DuckDB is not installed.")
    print("Run this once in PowerShell:")
    print("python -m pip install duckdb")
    sys.exit(1)

WORKING_DIR = Path(__file__).resolve().parent
PROJECT_DIR = WORKING_DIR.parent
RAW_DIR = PROJECT_DIR / "Raw Data"
STAGING_DIR = WORKING_DIR / "Staging"

# Snapshot-specific validation counts for the extracts used in this portfolio analysis.
EXPECTED_2025 = 1_740_700
EXPECTED_2026 = 2_166_058
EXPECTED_COMBINED = EXPECTED_2025 + EXPECTED_2026

DATASETS = {
    "2025": {"dataset_id": "73a2-6ar5", "pattern": "MyLA311_2025_Raw_Full_*.csv"},
    "2026": {"dataset_id": "2cy6-i7zn", "pattern": "MyLA311_2026_Raw_Full_*.csv"},
}

def latest_file(pattern):
    matches = sorted(RAW_DIR.glob(pattern), key=lambda p: p.stat().st_mtime)
    if not matches:
        raise FileNotFoundError(f"No file found in {RAW_DIR} matching {pattern}")
    return matches[-1]

def extraction_timestamp_from_name(path):
    m = re.search(r"_(\d{4}-\d{2}-\d{2})_(\d{6})\.csv$", path.name)
    if not m:
        return ""
    d, t = m.groups()
    return f"{d} {t[0:2]}:{t[2:4]}:{t[4:6]}"

def sql_quote_path(path):
    return str(path).replace("'", "''")

def main():
    STAGING_DIR.mkdir(parents=True, exist_ok=True)

    file_2025 = latest_file(DATASETS["2025"]["pattern"])
    file_2026 = latest_file(DATASETS["2026"]["pattern"])

    print("Los Angeles 311 staging build")
    print("Rules: R-01, R-02, R-03")
    print()
    print(f"2025 source: {file_2025.name}")
    print(f"2026 source: {file_2026.name}")
    print()

    con = duckdb.connect(database=":memory:")

    p25 = sql_quote_path(file_2025)
    p26 = sql_quote_path(file_2026)

    count_2025 = con.execute(
        f"SELECT COUNT(*) FROM read_csv_auto('{p25}', all_varchar=true, header=true)"
    ).fetchone()[0]
    count_2026 = con.execute(
        f"SELECT COUNT(*) FROM read_csv_auto('{p26}', all_varchar=true, header=true)"
    ).fetchone()[0]

    print(f"2025 rows found: {count_2025:,}")
    print(f"2026 rows found: {count_2026:,}")

    if count_2025 != EXPECTED_2025:
        raise ValueError(f"2025 row count mismatch. Expected {EXPECTED_2025:,}, found {count_2025:,}.")
    if count_2026 != EXPECTED_2026:
        raise ValueError(f"2026 row count mismatch. Expected {EXPECTED_2026:,}, found {count_2026:,}.")

    ts25 = extraction_timestamp_from_name(file_2025)
    ts26 = extraction_timestamp_from_name(file_2026)

    out_parquet = STAGING_DIR / "MyLA311_Combined_Staging_V1_2026-12-01.parquet"
    out_audit = STAGING_DIR / "MyLA311_Combined_Staging_V1_Audit_2026-12-01.csv"
    out_sql = sql_quote_path(out_parquet)

    query = f'''
    COPY (
        SELECT
            *,
            '2025' AS source_year,
            '{DATASETS["2025"]["dataset_id"]}' AS source_dataset_id,
            '{ts25}' AS extraction_timestamp,
            '{file_2025.name}' AS source_filename
        FROM read_csv_auto('{p25}', all_varchar=true, header=true)
        UNION ALL BY NAME
        SELECT
            *,
            '2026' AS source_year,
            '{DATASETS["2026"]["dataset_id"]}' AS source_dataset_id,
            '{ts26}' AS extraction_timestamp,
            '{file_2026.name}' AS source_filename
        FROM read_csv_auto('{p26}', all_varchar=true, header=true)
    )
    TO '{out_sql}'
    (FORMAT PARQUET, COMPRESSION ZSTD)
    '''

    print()
    print("Building combined staging parquet...")
    con.execute(query)

    combined_count = con.execute(f"SELECT COUNT(*) FROM read_parquet('{out_sql}')").fetchone()[0]
    cols = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{out_sql}')").fetchall()
    source_counts = con.execute(
        f"SELECT source_year, COUNT(*) FROM read_parquet('{out_sql}') GROUP BY source_year ORDER BY source_year"
    ).fetchall()

    if combined_count != EXPECTED_COMBINED:
        raise ValueError(f"Combined row count mismatch. Expected {EXPECTED_COMBINED:,}, found {combined_count:,}.")

    with out_audit.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["check", "value", "status"])
        w.writerow(["2025 source file", file_2025.name, "PASS"])
        w.writerow(["2025 rows", count_2025, "PASS"])
        w.writerow(["2026 source file", file_2026.name, "PASS"])
        w.writerow(["2026 rows", count_2026, "PASS"])
        w.writerow(["combined rows", combined_count, "PASS"])
        w.writerow(["expected combined rows", EXPECTED_COMBINED, "PASS"])
        w.writerow(["column count", len(cols), "PASS"])
        for yr, n in source_counts:
            w.writerow([f"{yr} rows in staging", n, "PASS"])

    print()
    print(f"Saved staging file: {out_parquet}")
    print(f"Saved audit file:   {out_audit}")
    print(f"Combined rows:      {combined_count:,}")
    print(f"Columns:            {len(cols)}")
    print()
    print("STAGING BUILD SUCCESS")

if __name__ == "__main__":
    main()
