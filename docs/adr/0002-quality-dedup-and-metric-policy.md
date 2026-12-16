# ADR-002: Timetable Deduplication, Outlier Quarantine & Honest Punctuality Metrics

## Status
Accepted (2026-12-16)

## Context
Profiling both Deutsche Bahn July 2025 files revealed four real-world data quality and metric-integrity challenges:
1. **Duplicate Timetable Snapshots:** `data-2025-07__4_.csv` contains **2,193,262 rows** but only **2,154,422 unique `id`s** (**38,840 duplicates** caused by hourly timetable snapshots updating the same stop `id`). Naive joining would fan out (duplicate) fact rows and inflate stop counts.
2. **Incomplete Telemetry Rows:** **3,300 rows** on `2025-07-31` have NULL `delay_in_min`, NULL `train_type`, and NULL `train_number`, plus 7 rows with malformed `train_type` tokens (`-`, `305`, `32.5`, `T4U`).
3. **Extreme Delay Outliers:** `delay_in_min` spans `-382` to `+847` minutes. Unchecked extreme telemetry glitches skew mean delay KPIs.
4. **Metric Bias in Official DB Punctuality:** Deutsche Bahn's official punctuality definition (`delay < 6 min`) **excludes canceled trains** from the denominator. Reporting punctuality alone makes high-cancellation stations look artificially reliable.

## Options Considered
1. **Silently drop bad rows and duplicates with `dropna()` / `drop_duplicates()`**
   * *Rejected:* Violates Day 4 auditing principles—hides how much data vanished and prevents reconciliation.
2. **Explicit Quarantine Gate + Deterministic Deduplication + Paired KPIs *(Chosen)***
   * Deduplicate Planned Timetable deterministically by keeping the **latest `snapshot_timestamp`** per `id` and routing all 38,840 superseded duplicates to `data/quarantine/planned_timetable_duplicates.parquet`.
   * Enforce 6 explicit validation rules on Actual Stops (including `delay_in_min` in `[-60, 360]` min and valid July 2025 timestamp window) and route all **3,350 failing rows (0.16%)** to `data/quarantine/actual_stops_quarantine.parquet` with pipe-delimited `failed_rules` reasons.
   * Retain unmatched stops (`28,738` rows without a planned timetable entry, 1.40%) in Silver with `has_timetable_match = False` and `operator_code = 'UNMATCHED'` rather than dropping real operational delays.
   * Report **DB Punctuality (<6m)**, **Strict Punctuality (<3m)**, **Avg Active Delay**, and **Cancellation Rate (%)** side by side across all Gold tables and Power BI pages.

## Decision
Implement the deterministic latest-snapshot deduplication, explicit 6-rule Quarantine gate with full row reconciliation (`Bronze = Silver + Quarantine + Duplicates`), and transparent dual reporting of punctuality alongside cancellation rate.

## Consequences
* **Positive:** Zero silent row loss (proven by `pytest`); prevents join fan-out inflation; eliminates mean-delay distortion from 43 extreme outliers; prevents stakeholders from being misled by cancellation-adjusted punctuality.
* **Negative / Risks:** Legitimate multi-hour disruptions exceeding `+360 min` (6 hours) are moved to Quarantine rather than included in active mean delay; analysts can still audit those 43 extreme events directly in `actual_stops_quarantine.parquet`.
