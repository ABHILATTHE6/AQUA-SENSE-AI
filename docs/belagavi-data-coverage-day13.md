# Day 13 — Belagavi Live Coverage Inspection & Alignment Audit

## What was checked

The National Water Data Portal catalogue page for Karnataka Ground Water Department telemetry was checked on 17 November 2026. It lists a six-hourly 2021–2025 CSV resource and a newer 2026–2030 CSV resource. The 2021–2025 resource page reports a data-last-updated date of 24 January 2026; the newer resource page reports 17 November 2026.

Catalogue:
https://nwdp.nwic.gov.in/en/dataset/ground-water-level-telemetry-hourly-karnataka-ground-water-department

The live catalogue confirms that both resource periods are published. It does not, by itself, confirm which stations fall within the Belagavi pilot radius or how many valid station-days overlap the weather series.

## Acquisition result in this development environment

The portal HTML and resource metadata were accessible, but the CSV download response was not retrievable in this development environment. A direct CSV fetch was rejected as an unsupported content type by the browsing path, and the local execution environment had no outbound DNS/network access. Therefore **no live groundwater rows, Belagavi station count, or station-to-weather match count is claimed by Day 13**. Do not treat the synthetic test fixtures as observed data.

The previously registered 2021–2025 file remains the correct resource to pair against a 2025 weather extraction. The 2026–2030 resource is a separate newer period and should not silently replace the historical file. Keep the source URL, resource ID, acquisition timestamp, byte count and SHA-256 in the raw-data provenance when either is downloaded.

## Day 13 implementation

The spatial readiness audit is hardened so a station that has some rows without coordinates and other rows with a valid, consistent coordinate is counted as a located station. Invalid coordinates are not allowed to overwrite a valid point. Equal-distance weather candidates are sorted deterministically and cannot trigger dictionary-comparison errors.

A new temporal coverage audit compares:
- complete daily Belagavi weather dates,
- groundwater station-day summary dates,
- the number and percentage of overlapping station-days,
- the number of overlapping days meeting the configured groundwater observation threshold,
- missing calendar days inside each observed date span.

This is a coverage report only. It does not merge measurements, claim spatial equivalence, or approve groundwater as a water-stress target.

## Run the local data acquisition

Download the 2021–2025 Karnataka GW resource from the portal, then run:

    python scripts/ingest_karnataka_groundwater.py --input <downloaded_2021_2025.csv>

Acquire the 2025 Belagavi weather series:

    python scripts/ingest_historical_weather.py --location belagavi_city_pilot --start-date 2025-01-01 --end-date 2025-12-31

Create groundwater local-day summaries and the spatial candidate report:

    python scripts/prepare_groundwater_alignment.py --input data/processed/reference/karnataka_groundwater.jsonl --weather-locations config/locations.json

Create the temporal coverage report:

    python scripts/audit_belagavi_data_coverage.py --weather-daily data/processed/belagavi_city_pilot/daily/2025-01-01_2025-12-31.jsonl --groundwater-daily data/processed/reference/karnataka_groundwater_daily.jsonl

Run the Belagavi spatial readiness report with the normalized groundwater observations:

    python scripts/check_study_area_readiness.py --study-area belagavi_city_pilot --groundwater-input data/processed/reference/karnataka_groundwater.jsonl

## Decision gate

Proceed to any manually selected paired analysis only after a candidate well is verified against its station metadata, coordinates, aquifer context, measurement datum, timestamp semantics and local relevance. Check date overlap and completeness using the new report. A nearby station and matching dates are necessary screening evidence, not sufficient validation.

No automatic weather-groundwater join is implemented.
