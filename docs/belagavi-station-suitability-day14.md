# Day 14 — Belagavi Groundwater Station Suitability Review

## Current source-catalogue findings (28 November 2026)

The National Water Data Portal exposes multiple Karnataka groundwater products. They are separate publications and must not be silently mixed:

1. **Karnataka Ground Water Department telemetry (2021–2025 and 2026–2030)** — the Department page describes six-hourly telemetry, station and geographic metadata, timestamps, and groundwater depth in metres. Its current catalogue page reports a November 28, 2026 metadata update.
2. **KWRIS Ground Water Telemetry Six Hourly Karnataka** — a separate collection with period-specific files for 2018–2020, 2021–2022, 2023–2024, 2025 parts 1 and 2, and 2026 parts 1 and 2. Its preview schema lists Station Code, State, District, block, Gram Panchayat, Basin/Sub-basin, Latitude, Longitude, Monitoring Date, and Ground Water Level. Resource metadata for a 2025 part reports "No License Provided"; verify the exact licence for the resource selected.
3. **Manual monthly groundwater series** — a separate monthly product with 2021–2025 and 2026–2030 resources. It is not six-hourly telemetry and must not be merged with the telemetry series as though the cadence were the same.

Portal pages:
- https://nwdp.nwic.gov.in/en/dataset/ground-water-level-telemetry-hourly-karnataka-department
- https://nwdp.nwic.gov.in/en/dataset/kwris-ground-water-telemetry-six-hourly-karnataka
- https://nwdp.nwic.gov.in/en/dataset/ground-water-level-manual-daily-karnataka

Publisher labels differ between products. Preserve the exact dataset page, resource URL/identifier, download time, source-provided date range, file size, checksum and licence metadata for every actual acquisition.

## Additional Belagavi district context

A Rajya Sabha reply dated March 16, 2026 reports that CGWB post-monsoon monitoring in November/December 2025 covered 69 wells in Belagavi district; 67 were in the 0–10 m below-ground-level range, and about 81% showed a rise relative to the 2015–2024 post-monsoon decadal mean. This is an official district-level summary, not a station inventory or daily label series. It can inform a separately defined seasonal/district context analysis only; it cannot identify a telemetry station or validate the daily composite index.

Source: https://sansad.in/getFile/annex/270/AS248_3sYyq.pdf?source=pqars

## Acquisition status

Catalogue metadata and preview headings were inspected on November 28, 2026. The portal CSV download and preview endpoints returned gateway/unsupported-content errors in this execution environment. No source CSV was downloaded here. Consequently, this commit reports no real station count, Belagavi well candidate, measurement coverage or spatial match.

The earlier Karnataka telemetry connector remains available for its registered 2021–2025 resource. Do not repoint its default URL at a KWRIS resource without recording that resource as a distinct provenance entry. Different product owners, periods, headers, cadence and licensing metadata need reconciliation first.

## Station review implementation

The new alignment module and CLI add a local review report for normalized groundwater observations. The report groups each station by source-product ID plus station ID, preventing records from separate telemetry products from being merged into one station history. It includes:
- source-product ID, station ID and metadata values (district, block, village/GP, basin, coordinates, elevation, station code/name where captured);
- coordinate consistency and missing-coordinate counts;
- conflicting district metadata;
- distance from the Belagavi city reference point and configured 15 km discovery radius;
- observed local-date span, unique days, missing calendar days inside the span, and observations per observed day;
- explicit caveats about aquifer, screened interval, measuring-point datum, sensor calibration, timezone and suitability as a model target.

A Belagavi district match and distance within 15 km create a **manual-review candidate only**. The 15 km circle is a city-centre discovery heuristic, not a district boundary, hydrological boundary, or validated model-grid matching threshold. Stations elsewhere in Belagavi district remain visible as district-context candidates outside the city radius.

No station is automatically approved. No weather-groundwater join is generated. Groundwater depth is treated as separate hydrological context, not as direct ground truth for surface-soil or crop water stress.

## Run locally after acquiring a source file

For the already registered 2021–2025 Department telemetry resource:

    python scripts/ingest_karnataka_groundwater.py --input <downloaded_department_telemetry.csv>

For a separately downloaded KWRIS six-hourly resource, use the exact resource download URL and catalogue page from its own portal entry, and write to a separate output path:

    python scripts/ingest_karnataka_groundwater.py --input <downloaded_kwris_2025_part1.csv> --url <exact_kwris_resource_download_url> --dataset-url https://nwdp.nwic.gov.in/en/dataset/kwris-ground-water-telemetry-six-hourly-karnataka --output data/processed/reference/kwris_2025_part1.jsonl --rejects data/processed/rejected/kwris_2025_part1.jsonl --report reports/data_quality/kwris_2025_part1.json

The parser recognizes the inspected KWRIS column labels, but this does not make the KWRIS and Department products interchangeable. Keep separate output files and verify the selected resource's licence, units, date interpretation and station-key semantics before combining any data.

Then inspect station metadata and temporal coverage:

    python scripts/review_groundwater_stations.py --input data/processed/reference/karnataka_groundwater.jsonl --study-area belagavi_city_pilot

Produce the separate daily coverage report after the Belagavi weather series is available:

    python scripts/prepare_groundwater_alignment.py --input data/processed/reference/karnataka_groundwater.jsonl --weather-locations config/locations.json

    python scripts/audit_belagavi_data_coverage.py --weather-daily data/processed/belagavi_city_pilot/daily/2025-01-01_2025-12-31.jsonl --groundwater-daily data/processed/reference/karnataka_groundwater_daily.jsonl

## Evidence needed before any station is selected

Before choosing a well for paired analysis, independently verify the station inventory and exact well identity, geographic coordinates, aquifer and screened interval, well construction, elevation and measuring-point datum, telemetry instrument/sensor calibration and maintenance, timestamp timezone and reporting schedule, source revision/licence, and date overlap with the selected weather grid. A catalogue description or coordinate proximity alone is insufficient.
