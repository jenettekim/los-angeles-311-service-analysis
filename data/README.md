# Data Sources

## Official Sources

This project uses publicly available City of Los Angeles MyLA311 service-request data.

| Source year | City dataset ID | API resource |
|---|---|---|
| 2025 | `73a2-6ar5` | `https://data.lacity.org/resource/73a2-6ar5.csv` |
| 2026 | `2cy6-i7zn` | `https://data.lacity.org/resource/2cy6-i7zn.csv` |

The analytical scope begins with the modernized MyLA311 era on **March 28, 2025**.

## Portfolio Extraction Snapshot

- 2025 raw rows: **1,740,700**
- 2026 raw rows: **2,166,058**
- Combined staging rows: **3,906,758**
- Final clean rows: **3,906,758**

## Matched Cross-Year Comparison

Cross-year demand comparisons use:
- **April 1-November 29, 2025**
- **April 1-November 29, 2026**

Matched-period totals:
- 2025: **1,528,554**
- 2026: **1,574,969**
- Combined: **3,103,523**

## Why Raw Data Is Not Stored in GitHub

Large source and intermediate files are excluded because they can be reproduced from the official public sources and would unnecessarily bloat the repository.

Excluded artifacts include:
- raw CSV downloads;
- staging and clean Parquet files;
- Tableau `.hyper` extracts;
- large intermediate CSVs.

## Reproducing Acquisition

From the source-code folder:

```bash
python la311_acquire.py test 2025
python la311_acquire.py test 2026
python la311_acquire.py full 2025
python la311_acquire.py full 2026
```

The acquisition script downloads official API data, preserves raw outputs, records extraction timestamps, and writes an extraction log.

## Expected Local Project Structure

```text
Project 1 - Los Angeles 311/
├── Raw Data/
└── Working/
    ├── Analysis/
    ├── Clean/
    ├── Staging/
    ├── Tableau/
    ├── Validation/
    └── *.py
```

## Owner Harmonization Dependency

The cleaning step requires an Owner harmonization crosswalk.

The original analytical build used:
`Los Angeles 311 Owner Harmonization Crosswalk 2026-11-28.xlsx`

The public repository includes the reproducible CSV crosswalk:
`owner_harmonization_crosswalk.csv`

It is stored in `data/` and preserves the approved mapping fields required by `la311_clean.py`. The public cleaning script reads this CSV directly, so the Owner harmonization step is now reproducible from repository contents.

The CSV contains **134 joinable raw Owner labels**. The original workbook also documents a blank Owner case, which is intentionally not represented as a CSV join key; blank/NULL Owner records remain excluded from longitudinal Owner comparison by the cleaning controls.

## Interpretation Note

311 request counts reflect both reporting behavior and administrative processes, not direct measures of underlying service need.

Recorded closure duration measures elapsed time between recorded creation and closure timestamps and should not be interpreted as a direct measure of service quality.
