# Day 20 — Telemetry Cadence Reliability Summary

## Goal

Extend the Day 19 timestamp-gap report with a statistical description of each station's observed interval pattern. This helps distinguish stations with consistently near-six-hour observations from sparse or irregular series before selecting candidate data for temporal analysis.

## Implemented

- Added per-station interval distribution summaries: minimum, median (P50), P90 and maximum elapsed hours between unique instants.
- Added the percentage of intervals within the configured tolerance of the diagnostic interval.
- Added descriptive cadence labels: insufficient intervals, mostly near expected interval, mixed regularity, or predominantly irregular intervals.
- Requires at least three intervals before assigning a regularity label; a sparse station is not given a confident label just because its one observed gap happens to be six hours.
- Keeps source product and station identity separate.
- Preserves Day 19 long-gap, duplicate and aligned-slot diagnostics.
- No missing values are filled, timestamps are generated, or station completeness is approved.

## Run

Use the existing local intake command with a locally obtained CSV:

    python scripts/run_belagavi_groundwater_intake.py --input "D:\path\to\groundwater.csv" --product-id karnataka_department_telemetry_2021_2025

Inspect:

    data/processed/groundwater_intake/<product_id>/interval_diagnostics.json

## Interpretation

The cadence labels are descriptive screening categories, not proof of the publisher's transmission policy or sensor health. The configured six-hour interval remains a reference. A station may report irregularly for legitimate operational reasons; investigate source metadata and station history before excluding it. The pipeline does not repair the series.

## Evidence limits

The code is tested using synthetic timestamps. No live NWDP telemetry CSV has been acquired in the project execution environment, so these tests do not establish actual station cadence or Belagavi coverage.
