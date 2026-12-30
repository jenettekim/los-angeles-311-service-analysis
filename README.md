# Los Angeles 311 Service Demand and Operational Analysis

**Portfolio project by Jenette Kim**  
MS Business Analytics, California State University, Los Angeles

[View the live Tableau Public dashboard](https://public.tableau.com/app/profile/jenette.kim2708/viz/LosAngeles311ServiceDemandandOperationalAnalysis_17985082180750/LosAngeles311DashboardV1)

---

## Project Overview

This project analyzes City of Los Angeles MyLA311 service-request data to identify recurring concentrations of recorded service demand and comparatively slow or changing closure patterns across request types, municipal owners, geographic areas, and time periods.

The project was designed as a reproducible end-to-end analytics workflow: official public data acquisition, staging, data quality validation, cleaning, exploratory analysis, findings validation, Tableau preparation, and public dashboard delivery.

The analysis is **descriptive rather than causal**. Recorded request volume and closure duration can support workload monitoring and operational review, but they do not independently establish underlying community need, staffing adequacy, resident satisfaction, or service quality.

---

## Business Question

> **Which MyLA311 request types, responsible departments, geographic areas, and time periods exhibit recurring concentrations of service demand or comparatively slow closure patterns, and which patterns may warrant prioritized operational review or cross-department coordination?**

---

## Dashboard

### Service Demand and Operational Analysis

![Los Angeles 311 Service Demand and Operational Analysis](assets/service-demand-overview.png)

### Operational and Closure Analysis

![Los Angeles 311 Operational and Closure Analysis](assets/operational-closure-analysis.png)

**Live Tableau Public:**  
[Open the published project](https://public.tableau.com/app/profile/jenette.kim2708/viz/LosAngeles311ServiceDemandandOperationalAnalysis_17985082180750/LosAngeles311DashboardV1)

The published Tableau workbook includes navigation between the service-demand overview and the operational/closure dashboard.

---

## Analytical Scope

The project focuses on the modernized MyLA311 era beginning **March 28, 2025**.

Official City of Los Angeles datasets:

| Source year | Dataset ID | Official API resource |
|---|---|---|
| 2025 | `73a2-6ar5` | https://data.lacity.org/resource/73a2-6ar5.csv |
| 2026 | `2cy6-i7zn` | https://data.lacity.org/resource/2cy6-i7zn.csv |

The two source datasets use matching 34-field schemas.

### Portfolio extraction snapshot

- **2025 raw rows:** 1,740,700
- **2026 raw rows:** 2,166,058
- **Combined staging rows:** 3,906,758
- **Final clean analytical rows:** 3,906,758

Because 2025 and 2026 do not represent equivalent full-year exposure periods, cross-year demand comparisons use a matched period:

- **April 1-November 29, 2025**
- **April 1-November 29, 2026**

Matched-period totals:

- **2025:** 1,528,554
- **2026:** 1,574,969
- **Combined:** 3,103,523
- **Year-over-year change:** **+3.04%**

---

## Analytical Framework

The analysis is organized around three pillars:

1. **Demand concentration**
   - Request type
   - Municipal owner
   - Council District
   - Monthly pattern

2. **Recorded closure patterns**
   - Median elapsed time between recorded creation and closure timestamps
   - Used only for groups that passed completeness and comparability checks

3. **Decision support**
   - Identification of patterns that may warrant targeted monitoring or operational review

---

## Technical Workflow

The public source-code pipeline follows this sequence:

```text
Official City API
      |
      v
la311_acquire.py
      |
      v
la311_stage.py
      |
      v
la311_clean.py
      |
      +--> Owner harmonization crosswalk
      |
      v
la311_explore.py
      |
      v
la311_validate_findings.py
      |
      v
la311_build_tableau_native_source.py
      |
      v
Tableau Public dashboards
```

### 1. Data acquisition

`src/la311_acquire.py`

- Downloads official City data through the public API.
- Separates raw source files from transformed outputs.
- Preserves source dataset IDs and extraction timestamps.
- Logs extraction metadata because the public datasets are mutable.

### 2. Staging

`src/la311_stage.py`

- Combines 2025 and 2026 source extracts.
- Preserves source year, dataset ID, extraction timestamp, and source filename.
- Verifies expected source and combined row counts.

### 3. Cleaning and quality assurance

`src/la311_clean.py`

- Applies data typing and timestamp parsing.
- Flags missing and implausible coordinates.
- Calculates recorded closure duration.
- Applies Owner harmonization.
- Builds closure-data eligibility fields.
- Preserves all source rows rather than globally deleting records.

### 4. Exploratory analysis

`src/la311_explore.py`

Produces matched-period analysis across:

- request type;
- standardized municipal Owner;
- Council District;
- month;
- eligible recorded closure-duration measures.

### 5. Findings validation

`src/la311_validate_findings.py`

Candidate findings are not promoted simply because the numerical difference is large. Shortlisted results are rechecked for:

- reproducibility;
- fair cross-year comparison;
- magnitude;
- data eligibility;
- semantic stability;
- persistence across matched months;
- alternative explanations;
- safe descriptive wording.

### 6. Tableau-ready source preparation

`src/la311_build_tableau_native_source.py`

- Builds the final Tableau-facing source.
- Verifies row counts.
- Rechecks the matched-period totals used in the dashboard.

---

## Data Quality and Validation

### Owner harmonization

Raw municipal Owner labels are not assumed to be longitudinally comparable.

The project uses:

`data/owner_harmonization_crosswalk.csv`

to map raw Owner labels to standardized Owner values and determine whether a label is eligible for cross-year analysis.

### Closure eligibility

Recorded closure-duration analysis is restricted using ClosedDate completeness:

- **>= 90% in both years:** suitable
- **75%-89.9% in both years:** caution
- **< 75% in either year:** investigate/exclude

### Geographic QA

Final Clean V1:

- **Valid coordinates:** 3,652,635
- **Missing coordinates:** 252,642
- **Plausibility exceptions:** 1,481
- **ZIP missing:** 221,236
- **Council District missing:** 288,545

Rows with missing or implausible coordinates are excluded from mapping use where necessary, not globally removed from the analytical dataset.

### Closure-duration QA

- **Negative closure durations:** 0
- **Valid recorded closure durations:** 3,701,920

Additional documentation:

- [Methodology](docs/methodology.md)
- [Data Validation](docs/data-validation.md)
- [Findings Validation](docs/findings-validation.md)
- [Data Sources and Reproducibility](data/README.md)

---

## Key Findings

### Overall recorded demand

Recorded MyLA311 requests increased from **1,528,554** in the matched 2025 period to **1,574,969** in the matched 2026 period, an increase of approximately **3.04%**.

This is a change in **recorded service requests**, not necessarily a 3.04% increase in underlying community need.

### Request-type concentration

| Request type | 2025 | 2026 |
|---|---:|---:|
| Information-Only | 377,962 | 371,595 |
| Illegal Dumping Item Pickup | 317,482 | 319,190 |
| Item Pickups | 310,312 | 321,822 |
| Graffiti Removal | 142,771 | 171,657 |
| Service Not Complete | 80,606 | 75,382 |
| Homeless Encampment | 64,146 | 67,087 |

**Graffiti Removal** increased by approximately **20.2%** in the matched period.

### Municipal Owner concentration

**LASAN** remained the dominant standardized Owner by recorded request volume:

- 2025: **789,072**
- 2026: **822,364**
- Approximate change: **+4.2%**

### Geographic concentration

**Council District 1** recorded the largest matched-period increase among numbered districts:

- 2025: **119,347**
- 2026: **141,649**
- Approximate change: **+18.7%**

These are raw counts and are **not population-adjusted rates**.

### Recorded closure duration

| Request type | Median days 2025 | Median days 2026 |
|---|---:|---:|
| Bus Stop Furniture | 13.32 | 6.58 |
| General Street Inspection | 2.09 | 1.24 |
| Illegal Dumping Item Pickup | 3.22 | 1.90 |
| Item Pickups | 2.76 | 2.10 |
| Street Pavement Issues | 8.74 | 3.96 |
| Street Sweeping | 3.71 | 2.71 |

| Standardized Owner | Median days 2025 | Median days 2026 |
|---|---:|---:|
| BSS-SMD | 6.17 | 3.03 |
| LASAN | 1.74 | 1.40 |
| LASAN-LSD | 7.24 | 0.87 |

These results describe recorded elapsed time and do **not** independently demonstrate service-quality improvement.

---

## Findings Intentionally Withheld From Straightforward Interpretation

- **RAP-Construction:** large matched-period change retained for further investigation because routing, category, or organizational changes may contribute.
- **Zero or near-zero closure medians:** may reflect same-day administrative closure or timestamp/process behavior.
- **Council District 0:** treated as a placeholder/unassigned value rather than a normal numbered district.
- **Unmatched Owner labels:** preserved as review items rather than silently recoded.

---

## Tools

- **Python 3.13**
- **DuckDB**
- **openpyxl**
- **Excel**
- **Tableau Public**
- **GitHub**

---

## Repository Structure

```text
los-angeles-311-service-analysis/
├── README.md
├── assets/
│   ├── README.md
│   ├── operational-closure-analysis.png
│   └── service-demand-overview.png
├── data/
│   ├── README.md
│   └── owner_harmonization_crosswalk.csv
├── docs/
│   ├── README.md
│   ├── data-validation.md
│   ├── findings-validation.md
│   └── methodology.md
└── src/
    ├── README.md
    ├── la311_acquire.py
    ├── la311_build_tableau_native_source.py
    ├── la311_clean.py
    ├── la311_explore.py
    ├── la311_stage.py
    └── la311_validate_findings.py
```

---

## Reproducing the Analysis

The repository intentionally does not store the multi-million-row raw or processed datasets.

To reproduce the workflow:

1. Clone or download the repository.
2. Install the Python dependencies used by the scripts.
3. Run the acquisition script to download the official City source data.
4. Stage the source years.
5. Run the cleaning workflow with the published Owner harmonization crosswalk.
6. Run exploratory analysis.
7. Run findings validation.
8. Build the Tableau-ready source.

Example acquisition commands:

```bash
python la311_acquire.py test 2025
python la311_acquire.py test 2026
python la311_acquire.py full 2025
python la311_acquire.py full 2026
```

See [data/README.md](data/README.md) and [docs/methodology.md](docs/methodology.md) for additional detail.

---

## Limitations

- 311 request volume reflects reporting behavior, access, routing, and administrative processes in addition to community conditions.
- Cross-year comparisons are matched by date but may still be affected by operational or taxonomy changes.
- Council District counts are not population-adjusted.
- Owner assignment reflects administrative routing and should not be equated directly with field staffing.
- Recorded closure timestamps do not establish whether a condition was substantiated, permanently resolved, or satisfactory to the resident.
- Descriptive changes should not be treated as causal evidence.

---

## Responsible Interpretation

> Recorded MyLA311 service request volume increased about 3.04% between comparable April 1-November 29 periods in 2025 and 2026. Changes were uneven across request categories and geographic districts, while selected eligible request types and municipal operating units had shorter median recorded closure durations. These findings provide descriptive evidence for targeted workload monitoring and operational review, while recorded request volumes and closure durations do not independently establish underlying community need or service quality.

---

## Author

**Jenette Kim**  
MS Business Analytics  
California State University, Los Angeles

[Tableau Public profile](https://public.tableau.com/app/profile/jenette.kim2708)
