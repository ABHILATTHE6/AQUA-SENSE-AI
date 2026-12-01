# Day 16 — Inventory-to-Telemetry Crosswalk Audit

## Goal

Day 16 adds a controlled comparison between a published groundwater inventory site and station-level telemetry metadata. The purpose is to identify which records deserve a human identity review—not to infer that two records describe the same well.

## Why this step is necessary

The CGWB January 2023 Belagavi inventory excerpt contains the site name Belgaum1, village Belgaum, coordinates 15.8667° N / 74.5000° E, well type Dug Well and a reported water level of 7.09 m below ground level. The record has a January 2023 period label but no exact observation timestamp in the extracted table. Therefore it cannot be aligned to a specific telemetry observation or treated as a daily target.

The NWDP Department and KWRIS products remain separate source products. A matching station name, village, district, or coordinate proximity can help prioritize a review, but it does not establish a cross-source station identity. Station codes, original inventories, well construction, aquifer/screen interval and measurement datum still require independent confirmation.

## What was implemented

- Added `src/alignment/groundwater_crosswalk.py` to compare each inventory site with station-level telemetry review output.
- Compares normalized inventory ID vs telemetry station ID, site name vs station name/code, village/GP, district and geographic distance.
- Reports separate proximity bands: co-located (up to 0.25 km), nearby (up to 1 km), local (up to 5 km), and beyond 5 km. These are transparent screening bands, not hydrological or legal boundaries.
- Keeps source product IDs separate and includes the telemetry station's screened date span for review.
- Flags missing station coordinates instead of guessing.
- Reports when no telemetry station inventory is available.
- Never approves a crosswalk, creates a daily join, or upgrades the inventory excerpt into a model target.

## Run it

First create the inventory review report:

    python scripts/review_groundwater_inventory_candidates.py --input data/reference_candidates/cgwb_belagavi_jan_2023_inventory.jsonl --study-area belagavi_city_pilot --output reports/alignment/belagavi_groundwater_inventory_review.json

After the normalized telemetry CSV has actually been acquired and the station review report has been generated:

    python scripts/ingest_karnataka_groundwater.py --product-id karnataka_department_telemetry_2021_2025
    python scripts/review_groundwater_stations.py --input data/processed/reference/karnataka_department_telemetry_2021_2025.jsonl --study-area belagavi_city_pilot --output reports/alignment/belagavi_groundwater_station_review.json
    python scripts/review_groundwater_crosswalk.py --inventory-report reports/alignment/belagavi_groundwater_inventory_review.json --telemetry-report reports/alignment/belagavi_groundwater_station_review.json

The crosswalk command writes `reports/alignment/belagavi_inventory_telemetry_crosswalk.json`. The reports directory is generated output and should not be committed with raw or derived user data.

## Current evidence limitation

The Department CSV download previously timed out, KWRIS downloads were unavailable through the execution environment, and no live NWDP telemetry rows or station inventory have been acquired. Consequently, Day 16 implements and tests the comparison workflow using synthetic station fixtures only. **No real telemetry station has been matched to CGWB Belgaum1, and no station count or telemetry date coverage is claimed.**

The next evidence milestone remains obtaining a permitted source CSV locally, preserving its provenance and licence metadata, and then running this review against real station records. Even a co-located candidate must remain unapproved until the original station inventory confirms well identity and measurement semantics.
