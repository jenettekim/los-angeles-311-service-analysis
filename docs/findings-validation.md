# Findings Validation

## Purpose

Candidate findings are not promoted to the dashboard merely because a numerical difference is large.

Shortlisted findings are recomputed from the Clean Analytical Dataset and evaluated using structured validation gates.

## Validation Gates

1. **Reproduce** — recompute directly from the clean analytical dataset.
2. **Fair comparison** — use matched dates for cross-year demand comparisons.
3. **Magnitude** — review both absolute and percentage change.
4. **Eligibility** — use approved geography, harmonized Owner labels, and eligible closure groups.
5. **Semantic stability** — identical labels do not by themselves rule out routing or taxonomy changes.
6. **Consistency** — check whether direction persists across matched months where relevant.
7. **Alternative explanations** — consider routing, reporting, administrative, and timestamp effects.
8. **Safe wording** — use descriptive language and avoid unsupported causal claims.

## Validated Dashboard Findings

### Overall matched-period demand
- 2025: **1,528,554**
- 2026: **1,574,969**
- Change: **+46,415**
- Percent change: **+3.04%**

### Graffiti Removal
- 2025: **142,771**
- 2026: **171,657**
- Approximate change: **+20.2%**

### Council District 1
- 2025: **119,347**
- 2026: **141,649**
- Approximate change: **+18.7%**

### LASAN
- 2025: **789,072**
- 2026: **822,364**
- Approximate change: **+4.2%**

## Validated Closure-Duration Shortlist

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

Safe interpretation: selected eligible request types and municipal owners had shorter median recorded closure durations in the matched 2026 period than in 2025.

This does **not** establish causal service improvement.

## Findings Withheld From Straightforward Interpretation

- **RAP-Construction:** large matched-period increase retained for further investigation.
- **Zero/near-zero closure medians:** may reflect administrative closure or timestamp behavior.
- **Council District 0:** treated as placeholder/unassigned rather than a normal district.
- **Unmatched Owner labels:** retained as a review item rather than silently recoded.

## Final Interpretation Standard

The dashboard supports workload monitoring, descriptive operational review, and prioritization of areas for follow-up. It does not independently establish service quality, staffing adequacy, resident satisfaction, underlying need, or causal explanations.
