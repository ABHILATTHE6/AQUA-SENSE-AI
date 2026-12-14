# Day 18 — Local Groundwater Intake & Evidence Bundle

## Purpose

The NWDP portal is currently reachable for catalogue metadata, but the CSV download links are not resolving from the project execution environment. Day 18 therefore adds an offline, one-command pipeline that starts from a CSV already downloaded by the operator. It does not invent or substitute telemetry data.

## Current source status checked December 13, 2026

The NWDP dataset page lists two distinct Department telemetry CSV products: 2021–2025 and 2026–2030. The dataset-level catalogue update is December 13, 2026 at 00:38 UTC. The 2021–2025 resource page reports data last updated January 24, 2026; the 2026–2030 resource page reports data last updated December 12, 2026. Both resource pages identify CSV format and the licence label `Other (Open)`.

The source registry stores each period separately. A dataset-level catalogue update date is not interpreted as a data coverage or last-updated date.

The two direct CSV URLs were attempted again from the execution environment on December 13, 2026. DNS resolution for `nwdp.nwic.gov.in` failed. The browser download links also could not be retrieved as CSV content. No live telemetry CSV bytes, station rows or station counts were obtained in this step.

## What was implemented

- Added `scripts/run_belagavi_groundwater_intake.py`, an offline pipeline for one operator-supplied CSV.
- Resolves exact product ID, resource ID, publisher, cadence, period and licence status from the source registry.
- Computes SHA-256 and byte-size provenance for the supplied file; it does not claim the pipeline downloaded it.
- Runs CSV normalization and quality profiling, preserving invalid rows in a separate quarantine JSONL.
- Runs Belagavi station metadata/temporal coverage review.
- Runs the CGWB inventory spatial review and inventory-to-telemetry crosswalk audit.
- Writes a reproducible bundle of normalized data, rejects, acquisition/quality report, station review, inventory review, crosswalk review and run summary under the Git-ignored `data/processed/groundwater_intake/<product_id>/` directory.
- Does not approve ground truth, select a telemetry station automatically or create a weather join.
- Added end-to-end tests using the existing synthetic CSV fixture; its rows are not real groundwater measurements.

## Download and run locally

Download the Department CSV from the official NWDP resource page and save it locally. Review the resource terms before using or redistributing it.

Official dataset page:
https://nwdp.nwic.gov.in/en/dataset/ground-water-level-telemetry-hourly-karnataka-ground-water-department

2021–2025 resource page:
https://nwdp.nwic.gov.in/en/dataset/ground-water-level-telemetry-hourly-karnataka-ground-water-department/resource/f6178453-cbc0-4005-98b3-8408e6dfc19a

2026–2030 resource page:
https://nwdp.nwic.gov.in/en/dataset/ground-water-level-telemetry-hourly-karnataka-ground-water-department/resource/97fc90ea-7275-436d-8202-cfcfe089c7f8

From the repository root in PowerShell, run the historical product first:

    python scripts/run_belagavi_groundwater_intake.py --input "D:\path\to\gwl_tel_6_hourly_karnataka_gw_ka_2021_2025.csv" --product-id karnataka_department_telemetry_2021_2025

For the separate newer product, use:

    python scripts/run_belagavi_groundwater_intake.py --input "D:\path\to\gwl_tel_6_hourly_karnataka_gw_ka_2026_2030.csv" --product-id karnataka_department_telemetry_2026_2030

For a quick parsing smoke test on a large file, add `--limit 1000`. This processes only the first 1,000 CSV data rows; it does not download or validate the whole source file.

## Output files

The default output folder for the historical product is:

    data/processed/groundwater_intake/karnataka_department_telemetry_2021_2025/

It contains:
- `normalized_observations.jsonl`
- `rejected_rows.jsonl`
- `acquisition_report.json`
- `station_review.json`
- `inventory_review.json`
- `crosswalk_review.json`
- `run_summary.json`

All outputs stay in the Git-ignored processed-data layer. The original CSV remains untouched at its supplied path.

## Test evidence and limits

The CI test fixture contains three synthetic rows across two synthetic station identities. It exercises the complete offline pipeline only. It is not a sample of live NWDP observations and must not be used to infer Belagavi station coverage.

A successful local run on real data will report actual file hash, accepted/rejected row counts, unique station/product pairs, date ranges, Belagavi screening statuses and crosswalk candidates. A candidate still requires source-inventory and measurement-datum verification. No automatic identity match, temporal join or predictive-accuracy claim is produced.


## Day 20 — Telemetry Cadence Reliability Summary

- Added per-station minimum, median, P90 and maximum observed interval hours.
- Added percentage of intervals within the configured diagnostic tolerance.
- Added cadence regularity labels, with a minimum of three intervals required for assessment.
- Kept the assessment descriptive; no timestamps or observations are synthesized and completeness is not approved.
- Added tests for regular, sparse and mixed interval patterns.
- Live telemetry remains pending a locally supplied NWDP CSV; tests use synthetic timestamps only.
