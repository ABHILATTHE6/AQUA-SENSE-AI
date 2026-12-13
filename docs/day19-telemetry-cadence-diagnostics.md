# Day 19 — Telemetry Cadence & Missing-Interval Diagnostics

## Goal

Add transparent time-interval diagnostics before any groundwater time-series is aligned with weather or considered for model training. The Department resource is described as six-hourly, but that label must not be treated as proof that every station reports four times every day.

## Implemented

- Added `src/quality/telemetry_intervals.py` to group observations by source product and station identity.
- Counts duplicate instants, intervals within a configurable tolerance, shorter intervals and long gaps.
- For long gaps close to whole multiples of the six-hour diagnostic interval, reports estimated absent slots. Irregular gaps are explicitly not converted into a slot count.
- Keeps different source products separate even if their station identifiers happen to match.
- Does not impute values, synthesize timestamps, or approve completeness.
- Integrated the diagnostic report into the Day 18 local intake command as `interval_diagnostics.json`.
- Added tests for regular intervals, duplicates, aligned gaps, irregular gaps, source-product isolation and invalid timestamps.

## Run

Use the Day 18 local intake command after obtaining a real CSV:

    python scripts/run_belagavi_groundwater_intake.py --input "D:\path\to\groundwater.csv" --product-id karnataka_department_telemetry_2021_2025

The report is written to:

    data/processed/groundwater_intake/<product_id>/interval_diagnostics.json

## Interpretation safeguards

The six-hour interval is a diagnostic reference only. The report does not prove the provider's exact transmission schedule or treat absent observations as confirmed failures. Long-gap slot estimates are shown only when the gap is close to a whole number of configured intervals. No values are filled and no model target is approved.

## Evidence limitation

The portal CSV endpoints could not be resolved from the execution environment during the preceding build. CI tests use synthetic fixtures; they demonstrate software behavior only and are not evidence of live station cadence or coverage. Real station diagnostics remain pending the operator-supplied CSV.
