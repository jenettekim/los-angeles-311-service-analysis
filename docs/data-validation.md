# Data Validation

## Purpose

This document summarizes the controls used to determine whether fields and measures were suitable for cross-year analysis.

The cleaning process preserves source rows and adds flags, harmonized fields, and eligibility indicators so downstream analyses can apply the appropriate subset.

## Source Validation

Official City of Los Angeles datasets:
- 2025: `73a2-6ar5`
- 2026: `2cy6-i7zn`

Portfolio extraction counts:
- 2025: **1,740,700**
- 2026: **2,166,058**
- Combined staging: **3,906,758**
- Final clean analytical dataset: **3,906,758**

## Validation Rules

### R-01 — Official sources and provenance
Use official City sources only.

### R-02 — Analytical era
March 28, 2025 marks the start of the modernized-system analytical era.

### R-03 — Extraction metadata
Preserve extraction timestamps and source identifiers.

### R-04 — Request type
Approved for cross-year analysis after inventory review.

### R-05 — Status
Approved for descriptive cross-year use.

### R-06 — Owner harmonization
Raw Owner labels require harmonization before longitudinal comparison.

The cleaning workflow expects a crosswalk containing:
- raw Owner label;
- standardized Owner;
- classification;
- mapping status;
- longitudinal-analysis eligibility.

### R-07 — Closure eligibility
- **>= 90% in both years:** `SUITABLE`
- **75%-89.9% in both years:** `CAUTION`
- **below 75% in either year:** `INVESTIGATE_EXCLUDE`

### R-08 — Coordinate QA
Final Clean V1:
- Valid coordinates: **3,652,635**
- Missing coordinates: **252,642**
- Plausibility exceptions: **1,481**

Flagged coordinates are excluded from mapping use, not globally removed.

### R-09 — Geographic aggregations
Approved candidate fields include ZIP and Council District.

Missingness:
- ZIP missing: **221,236**
- Council District missing: **288,545**

### R-10 — Composite Location
Composite `Location` is not used as the canonical cross-year geography field.

### R-11 — Unequal exposure periods
Cross-year demand comparisons use April 1-November 29 in both years.

### R-12 — Methodology versioning
Methodology changes are documented rather than silently replacing prior logic.

## Owner Harmonization Crosswalk

Public implementation:
- the cleaned crosswalk is published under `data/owner_harmonization_crosswalk.csv`;
- it preserves the approved mapping fields required by `la311_clean.py`;
- the public cleaning script reads the CSV directly.

This makes the Owner harmonization step reproducible from repository contents.

The published CSV contains **134 joinable raw Owner labels**: 96 approved mappings/exact matches, 36 review-required labels, and 2 explicitly excluded nonproduction/unknown labels. The original workbook also documents a blank Owner case; that row is not emitted as a CSV join key because a blank/NULL value cannot participate in the exact raw-label join. Blank Owner records remain ineligible for longitudinal Owner comparison under the cleaning controls.

## Closure-Duration QA

Closure duration is computed only when CreatedDate and ClosedDate are valid and ClosedDate is not earlier than CreatedDate.

Final checks:
- Negative closure durations: **0**
- Valid recorded closure durations: **3,701,920**

## Row-Preservation Policy

No global row deletion is performed in Clean V1. QA flags and eligibility fields control downstream inclusion.
