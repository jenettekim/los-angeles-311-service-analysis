# Methodology

## Project Overview

This project analyzes City of Los Angeles MyLA311 service-request data to identify recurring concentrations of recorded service demand and comparatively slow or changing closure patterns across request types, municipal owners, geographic areas, and time periods.

The analysis is descriptive. It is designed to support operational review and cross-department coordination, not to establish causal claims about staffing, service quality, underlying community need, or resident satisfaction.

## Business Question

> Which MyLA311 request types, responsible departments, geographic areas, and time periods exhibit recurring concentrations of service demand or comparatively slow closure patterns, and which patterns may warrant prioritized operational review or cross-department coordination?

## Analytical Scope

- Modernized-system analytical start: **March 28, 2025**
- 2025 source dataset ID: **73a2-6ar5**
- 2026 source dataset ID: **2cy6-i7zn**
- Cross-year matched period: **April 1-November 29** in each year

Matched-period request counts:
- 2025: **1,528,554**
- 2026: **1,574,969**
- Combined: **3,103,523**
- Year-over-year change: **+3.04%**

## Analytical Pillars

1. Demand concentration
2. Closure-process patterns where valid
3. Decision support and targeted operational review

## Reproducible Pipeline

1. `la311_acquire.py` — acquire official source data and log extraction metadata.
2. `la311_stage.py` — combine source years and preserve provenance.
3. `la311_clean.py` — apply typing, QA flags, Owner harmonization, and closure eligibility.
4. `la311_explore.py` — produce matched-period exploratory analysis.
5. `la311_validate_findings.py` — validate shortlisted findings and apply safe-wording checks.
6. `la311_build_tableau_native_source.py` — prepare and verify the Tableau-ready source.

## Key Methodological Controls

### Source provenance
Only official City of Los Angeles MyLA311 sources are used. Extraction metadata is preserved because the public datasets are mutable.

### Request type
Request type is used for cross-year analysis after confirming inventory consistency.

### Status
Status is used descriptively across years.

### Municipal Owner
Raw Owner labels are harmonized before longitudinal comparison.

### Closure eligibility
- **>= 90% ClosedDate completeness in both years:** suitable
- **75%-89.9% in both years:** caution
- **< 75% in either year:** investigate/exclude

### Geography
Missing or implausible coordinates are flagged and excluded from maps, but rows are not globally removed. Council District and ZIP are approved aggregation fields. Composite `Location` is not used as the canonical cross-year geography.

### Matched-period comparison
Unequal source periods are not treated as equivalent full years. Cross-year comparisons use matched dates or normalized measures.

## Interpretation Rules

Recorded 311 volume reflects both reporting behavior and administrative processes. It is not a direct measure of underlying service need.

Recorded closure duration is elapsed time between recorded creation and closure timestamps. It does not independently establish substantiation, resident satisfaction, permanent resolution, service quality, or staffing effects.

## Primary Finding Summary

- Matched-period recorded request volume increased approximately **3.04%** from 2025 to 2026.
- **Graffiti Removal** increased materially.
- **Council District 1** showed the largest absolute matched-period increase among numbered districts.
- **LASAN** remained the dominant standardized Owner.
- Selected eligible request types and municipal owners showed shorter median recorded closure durations in 2026 than in 2025.

These findings support targeted review rather than causal conclusions.
