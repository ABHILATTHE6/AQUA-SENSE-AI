# Changelog

## Day 18 — Local Groundwater Intake & Evidence Bundle

- Added a single offline CLI to normalize one supplied groundwater CSV and run the station review, CGWB inventory review and inventory-to-telemetry crosswalk in sequence.
- Recorded source-file byte size and SHA-256 separately from the source resource provenance; the pipeline does not claim to download the supplied file.
- Added a reproducible output bundle under the Git-ignored processed-data directory, including normalized records, rejected rows, station/inventory/crosswalk reports and a run summary.
- Added end-to-end tests using the three-row synthetic fixture; no real telemetry observation is inferred from those rows.
- Rechecked NWDP on December 13, 2026: the dataset page metadata was updated December 13 at 00:38 UTC; the 2021–2025 resource data date remains January 24, 2026; the distinct 2026–2030 resource data date is December 12, 2026. Both resource pages show CSV and licence label Other (Open).
- Retried both Department CSV URLs, but DNS resolution failed in this execution environment. No live CSV bytes, station records or station counts were acquired.
- No automatic crosswalk approval, weather join, ground-truth approval or predictive-accuracy claim was added.

## Day 17 — NWDP Catalogue Refresh & Resumable CSV Acquisition

- Rechecked the live Karnataka Department groundwater catalogue on December 2, 2026 and refreshed the 2021–2025 resource ID and download path.
- Registered the separate 2026–2030 six-hourly Department resource with its own resource ID, period, last-updated date, licence label and raw filename.
- Preserved the distinction between dataset metadata update dates and resource data-last-updated dates.
- Added validator-checked HTTP Range resume for interrupted large CSV downloads; a partial file is resumed only for the same URL with an ETag or Last-Modified validator.
- Added safe restart behavior when the portal ignores Range, and size/content checks before atomic promotion into the raw layer.
- Added tests for interrupted downloads, range resume, changed/no range support and resource registry freshness.
- Attempted the refreshed Department CSV and portal API from the execution environment; DNS resolution for nwdp.nwic.gov.in failed, so no CSV bytes, telemetry rows or station counts were acquired.
- No source data were fabricated or committed; live station matching remains pending a local permitted download.

## Day 16 — Inventory-to-Telemetry Crosswalk Review

- Added a cross-source candidate audit between published groundwater inventory sites and telemetry station review reports.
- Compared station identifiers, site names/codes, village/GP, district and Haversine coordinate proximity as separate evidence signals.
- Added explicit co-located, nearby, local and beyond-local proximity bands; the bands are review thresholds, not automatic identity rules.
- Preserved missing coordinates, source-product identity and telemetry date span without inventing unknown values.
- Added an inventory-to-telemetry crosswalk CLI, synthetic tests and an evidence/limitations guide.
- Enforced no automatic crosswalk approval and no weather/time-series join.
- No real NWDP telemetry CSV or station list was available; no CGWB Belgaum1 telemetry match or live station count is claimed.

## Day 15 — Resource-Level Groundwater Acquisition & Belagavi Inventory Evidence

- Added a resource-level registry for the Department 2021–2025 telemetry CSV and the two separate KWRIS 2025 parts, including exact resource IDs, download URLs, cadence, period, publisher and licence metadata.
- Made groundwater ingestion product-aware so raw, normalized, rejected-row and report paths are isolated per source resource.
- Added resource ID, product ID, cadence, period and licence provenance to normalized observation metadata.
- Required explicit licence-status acknowledgement before processing KWRIS resources whose portal metadata says "No License Provided".
- Added response content-type checks to avoid saving HTML/JSON error pages as CSV files.
- Added tests for source registry validation, no-licence acknowledgement, product provenance, atomic CSV download behavior and HTML error rejection.
- Recorded a real CGWB January 2023 Belagavi inventory excerpt for the Belgaum1 Dug Well (15.8667, 74.5000; 7.09 m bgl), approximately 1.6933 km from the Belagavi city reference point.
- Added a spatial-only inventory review CLI; the CGWB excerpt lacks an exact observation timestamp and is not eligible for daily weather joins or a daily model target.
- Attempted NWDP CSV download and structured API retrieval. Network DNS failure and CSV endpoint errors prevented acquisition of live telemetry bytes; no telemetry row or station count is claimed.

## Day 14 — Belagavi Groundwater Station Suitability Review

- Added a station-level metadata and temporal-coverage screening report, with no automatic approval or weather join.
- Classified Belagavi district records separately from stations within the city-reference discovery radius; the 15 km radius remains a heuristic only.
- Added checks for coordinate consistency, conflicting district labels, timezone-aware timestamps, local-day coverage, duplicate timestamps, and observations per observed day.
- Extended the Karnataka groundwater CSV header resolver for the KWRIS six-hourly preview's Station Code, Monitoring Date, Ground Water Level, block_name, GP Name, and Sub Basin fields.
- Added per-row dataset catalogue URL provenance so distinct portal products can be recorded without overwriting the previously registered resource metadata.
- Documented current NWDP product differences, resource-level licensing caveats, and CGWB's district-level 2025 post-monsoon context.
- Confirmed no actual groundwater CSV was downloadable in this execution environment; no station counts, selected wells, or live coverage results are claimed.

## Day 12 — Belagavi Pilot Study Area & Local-Time Weather Acquisition

- Added a documented Belagavi city pilot coordinate from the Belagavi Cantonment Board city-map reference while retaining the neutral demo location.
- Added a study-area registry with timezone, coordinate provenance, ERA5 model choice, grid-resolution caveat and a station-discovery radius.
- Updated historical Open-Meteo ingestion to accept validated IANA timezones and preserve provider offsets on normalized hourly observations.
- Fixed local-time timestamps being incorrectly labelled as UTC when the provider returns naive timestamps for a non-UTC timezone.
- Updated daily historical aggregation to use the configured local calendar timezone.
- Added a study-area readiness CLI for reporting nearby groundwater station candidates without creating a join.
- Added tests for timezone normalization, local-day aggregation, study-area configuration and station proximity.
- Documented that ERA5 reanalysis is a gridded estimate and that live data acquisition and station validation remain to be executed.


## Day 11 — Groundwater Daily Summaries & Weather Alignment Audit

- Added local-calendar aggregation of six-hourly station readings with timezone conversion, mean/median/range/latest summaries, and observation-count coverage.
- Retained incomplete station-days with explicit sufficiency status; no missing observations are imputed.
- Added duplicate timestamp and station-coordinate consistency safeguards.
- Added Haversine proximity candidates between groundwater stations and configured weather points, with configurable radius and ambiguity margin.
- Prevented automatic joins where coordinates are missing, the nearest point is too far away, or the nearest choice is ambiguous.
- Added an offline preparation CLI, JSON audit report, timezone-aware daily weather aggregation option, tests, and alignment protocol documentation.
- Kept all groundwater records as candidate hydrological context; no composite-index ground-truth or predictive-accuracy claim is made.


## Day 10 — Karnataka Groundwater Reference Acquisition & Quality Review

- Added a streaming CSV acquisition path for Karnataka Ground Water Department telemetry published through the National Water Data Portal.
- Added header-resilient normalization into the reference-target contract, retaining station metadata, optional coordinates, explicit timezone assumptions, and candidate-only independence status.
- Added SHA-256 provenance, a download-size cap, raw-file preservation, offline processing mode, and a CLI row limit for smoke checks.
- Added a streaming quality profile for coverage, station and district counts, timestamp span, coordinate completeness, depth range, and rejection reasons.
- Added duplicate station/timestamp detection and rejected-row quarantine instead of silent imputation or correction.
- Added source and reference-target registry entries, a synthetic CSV fixture, tests, and acquisition documentation.
- No source data are stored in Git; predictive accuracy remains unassessed pending target-suitability and alignment review.


## Day 9 — Independent Reference Target & Forecasting Readiness

- Added a machine-readable reference-target contract for sourced numeric measurements and categorical assessments.
- Added validation for timezone-aware timestamps, source identity, target variable/unit compatibility, finite values, spatial/temporal support, and review provenance.
- Added a mechanical independence screen that flags shared source or target-concept overlap against model inputs.
- Registered NASA SMAP, CGWB groundwater monitoring, official drought classifications, and local field assessments as candidates with explicit usage limitations.
- Documented that source independence alone does not establish target validity and that component-level soil-moisture comparison is not full-index ground truth.
- Added deterministic tests for valid targets, invalid units/ranges, missing review metadata, and overlap safeguards.
- No external reference observations were downloaded or treated as ground truth in this step.

## Day 8 — Baseline Evaluation & Time-Aware Comparison

- Added chronological train/validation/test partitioning based on unique calendar dates; all locations from the same day remain in one partition.
- Rejected duplicate date/location observations and invalid or too-short time windows rather than silently splitting them.
- Added a deterministic sensitivity report comparing the default water-stress index with alternative weight and threshold configurations.
- Reported score distribution, category counts, mean/max absolute score shifts, and category-change rates.
- Added descriptive sensitivity summaries for chronological periods when at least three unique dates are available.
- Explicitly disclosed that no independent ground-truth target is available and predictive accuracy has not been assessed.
- Added a JSON report CLI, automated tests, and an evaluation-protocol document.

## Day 7 — Water-Stress Target Definition & Transparent Baseline Index

- Defined an explicitly exploratory 0–100 rule-based water-stress screening index.
- Added rainfall-deficit, soil-moisture-deficit, evaporative-demand, and heat components with documented default weights.
- Exposed component scores and weighted contributions for interpretation.
- Added configurable thresholds and weight-sum validation.
- Added strict input checks for missing/non-finite values, negative rainfall/ET₀, and out-of-range soil moisture.
- Added a JSONL CLI for scoring daily weather records.
- Added tests for dry/hot versus wet/cool cases, score bounds, explanation fields, and invalid inputs.
- Documented that the index is not a drought probability and requires local calibration before operational use.

## Day 6 — Data Quality Profiling & Leakage-Safe Features

- Added a deterministic daily-data quality profiler with row counts, date coverage, duplicates, calendar gaps, completeness, and numeric distribution statistics.
- Added Tukey IQR outlier counts as review signals rather than automatic corrections.
- Added explicit review flags for duplicate dates, calendar gaps, missing values, and IQR outliers.
- Added leakage-safe lag features at 1, 3, and 7 days for core weather variables.
- Added prior-window rolling statistics while excluding the current observation from every window.
- Required complete prior calendar windows for rolling features so gaps do not masquerade as continuous history.
- Added CLI tools for profiling datasets and generating feature JSONL outputs.
- Added tests proving current-day values cannot leak into rolling features and that calendar gaps suppress invalid windows.

## Day 5 — Historical Weather & Training Input Layer

- Added a bounded Open-Meteo Historical Weather API adapter using the `/v1/archive` endpoint.
- Added configurable historical date ranges and reanalysis model selection with a 366-day safety bound.
- Added canonical normalization for temperature, relative humidity, precipitation, ET₀, and near-surface soil moisture.
- Preserved raw reanalysis payloads with ingestion provenance.
- Added a daily aggregation layer for model inputs: sums for rainfall/ET₀ and means for state variables.
- Excluded incomplete hourly days instead of silently imputing missing values.
- Added a historical ingestion CLI and deterministic fixture-based tests.
- Documented the historical data and modeling boundary.

## Day 4 — First Real Weather Ingestion Connector

- Implemented an Open-Meteo Forecast API adapter using Python's standard-library HTTP stack.
- Added provider-to-canonical mappings for precipitation, temperature, humidity, ET₀, and near-surface soil moisture.
- Added deterministic UTC timestamp normalization and `estimated` quality semantics for forecast values.
- Added raw provider payload capture with provenance through the existing `RawRecord` contract.
- Added processed JSONL persistence for validated canonical observations.
- Added a command-line ingestion entry point driven by `config/locations.json`.
- Added deterministic fixture-based tests covering URL construction, response validation, normalization, provenance, adapter behavior, and end-to-end layer persistence.
- Upgraded CI to install pytest and execute the test suite on pushes and pull requests.

## Day 3 — Data Registry & Ingestion Skeleton

- Added a machine-readable source registry for initial weather, soil-moisture, and groundwater sources.
- Added a source-agnostic `SourceAdapter` contract and raw-record provenance model.
- Added deterministic raw-data partitioning and JSON batch storage helpers.
- Documented raw, processed, sample, schema, and contract data layers.
- Added ingestion unit tests.

## Day 2 — Data Contract & Canonical Schema

- Upgraded the observation schema with a controlled canonical variable vocabulary.
- Defined canonical units, ranges, time-grain expectations, identity rules, and quality semantics.
- Added source-to-canonical mapping guidance and required ingestion metadata.
- Added a standard-library validator for application-level ingestion guardrails.
- Added validation tests for valid data and common contract violations.
- Added project packaging and pytest configuration.

## Day 1 — Project Foundation

- Established AQUA-SENSE AI project identity and scope.
- Added project charter with goals, non-goals, success criteria, and risks.
- Added layered system architecture.
- Added development roadmap.
- Added initial canonical environmental observation JSON Schema.
- Added CI scaffold.
