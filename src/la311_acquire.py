"""Reproducible acquisition of City of Los Angeles MyLA311 source data.

Downloads the 2025 and 2026 modernized-era datasets from the official
City of Los Angeles Socrata API, preserves raw extracts, and records
extraction metadata for reproducibility.
"""

from __future__ import annotations

import csv
import io
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# -----------------------------------------------------------------------------
# Los Angeles 311 reproducible acquisition script
# Project rules implemented here: R-01, R-02, R-03
# - Use official City of Los Angeles MyLA311 modernized-era sources.
# - Preserve untouched API outputs separately from transformed data.
# - Record extraction metadata because the source datasets are mutable.
# -----------------------------------------------------------------------------

DATASETS = {
    "2025": {
        "dataset_id": "73a2-6ar5",
        "base_url": "https://data.lacity.org/resource/73a2-6ar5.csv",
        "system_period_start": "2025-03-28",
    },
    "2026": {
        "dataset_id": "2cy6-i7zn",
        "base_url": "https://data.lacity.org/resource/2cy6-i7zn.csv",
        "system_period_start": "2026-01-01",
    },
}

TEST_LIMIT = 1000
FULL_PAGE_SIZE = 50000
USER_AGENT = "LA311-Portfolio-Acquisition/1.0"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def safe_stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def project_paths() -> tuple[Path, Path, Path]:
    """Infer project folders from the script location.

    Expected location:
      Project 1 - Los Angeles 311 / Working / la311_acquire.py

    Output:
      Raw Data / untouched API extracts
      Working / extraction_log.csv
    """
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent
    raw_dir = project_root / "Raw Data"
    working_dir = project_root / "Working"
    raw_dir.mkdir(parents=True, exist_ok=True)
    working_dir.mkdir(parents=True, exist_ok=True)
    return project_root, raw_dir, working_dir


def request_csv(base_url: str, params: dict[str, str | int], timeout: int = 120) -> str:
    url = f"{base_url}?{urlencode(params)}"
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8-sig")


def append_log(log_path: Path, row: dict[str, str | int]) -> None:
    fieldnames = [
        "run_id",
        "dataset_year",
        "dataset_id",
        "endpoint",
        "mode",
        "started_at_utc",
        "finished_at_utc",
        "output_filename",
        "rows_extracted",
        "status",
        "rule_refs",
        "notes",
    ]
    exists = log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def acquire_test(year: str, raw_dir: Path) -> tuple[Path, int]:
    meta = DATASETS[year]
    params = {
        "$limit": TEST_LIMIT,
        "$order": "casenumber",
    }
    text = request_csv(meta["base_url"], params)
    filename = f"MyLA311_{year}_Raw_Test_{TEST_LIMIT}_{safe_stamp()}.csv"
    output_path = raw_dir / filename

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    with output_path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerows(rows)

    data_rows = max(0, len(rows) - 1)
    return output_path, data_rows


def acquire_full(year: str, raw_dir: Path) -> tuple[Path, int]:
    """Download the full resource in pages without altering returned columns.

    Important: the source is mutable. This script records run timestamps but does
    not claim the source is a transactionally frozen snapshot. Preserve each run.
    """
    meta = DATASETS[year]
    filename = f"MyLA311_{year}_Raw_Full_{safe_stamp()}.csv"
    output_path = raw_dir / filename

    offset = 0
    total_rows = 0
    wrote_header = False

    with output_path.open("w", newline="", encoding="utf-8") as out:
        while True:
            params = {
                "$limit": FULL_PAGE_SIZE,
                "$offset": offset,
                "$order": "casenumber",
            }
            text = request_csv(meta["base_url"], params, timeout=180)
            reader = csv.reader(io.StringIO(text))
            rows = list(reader)
            if not rows:
                break

            header = rows[0]
            data_rows = rows[1:]
            writer = csv.writer(out)
            if not wrote_header:
                writer.writerow(header)
                wrote_header = True

            writer.writerows(data_rows)

            batch_rows = len(data_rows)
            total_rows += batch_rows
            print(f"{year}: downloaded {total_rows:,} rows", flush=True)

            if batch_rows < FULL_PAGE_SIZE:
                break

            offset += FULL_PAGE_SIZE
            time.sleep(0.20)

    return output_path, total_rows


def main() -> int:
    print("Los Angeles 311 reproducible acquisition")
    print("Rules: R-01, R-02, R-03")
    print()

    if len(sys.argv) < 3:
        print("Usage:")
        print("  python la311_acquire.py test 2025")
        print("  python la311_acquire.py test 2026")
        print("  python la311_acquire.py full 2025")
        print("  python la311_acquire.py full 2026")
        return 2

    mode = sys.argv[1].lower().strip()
    year = sys.argv[2].strip()

    if mode not in {"test", "full"}:
        print("Mode must be 'test' or 'full'.")
        return 2
    if year not in DATASETS:
        print("Year must be 2025 or 2026.")
        return 2

    _, raw_dir, working_dir = project_paths()
    log_path = working_dir / "LA311_Extraction_Log.csv"
    meta = DATASETS[year]

    run_id = f"{safe_stamp()}_{year}_{mode}"
    started = utc_now_iso()
    output_filename = ""
    rows_extracted = 0
    status = "FAILED"
    notes = ""

    try:
        if mode == "test":
            output_path, rows_extracted = acquire_test(year, raw_dir)
        else:
            output_path, rows_extracted = acquire_full(year, raw_dir)
        output_filename = output_path.name
        status = "SUCCESS"
        print(f"Saved: {output_path}")
        print(f"Rows extracted: {rows_extracted:,}")
    except Exception as exc:
        notes = f"{type(exc).__name__}: {exc}"
        print(f"ERROR: {notes}")
    finally:
        finished = utc_now_iso()
        append_log(
            log_path,
            {
                "run_id": run_id,
                "dataset_year": year,
                "dataset_id": meta["dataset_id"],
                "endpoint": meta["base_url"],
                "mode": mode,
                "started_at_utc": started,
                "finished_at_utc": finished,
                "output_filename": output_filename,
                "rows_extracted": rows_extracted,
                "status": status,
                "rule_refs": "R-01;R-02;R-03",
                "notes": notes,
            },
        )
        print(f"Run log: {log_path}")

    return 0 if status == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
