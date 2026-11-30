# AQUA-SENSE AI

**AI-Powered Local Water Stress & Smart Irrigation Intelligence Platform**

AQUA-SENSE AI is an end-to-end AI/Data Science platform designed to analyze environmental conditions, explain water-stress signals, and support informed water and irrigation decisions.

## Core question

**Where is water stress increasing, why might it be increasing, and what could happen under alternative scenarios?**

## Architecture

`External Data → Ingestion → Raw Storage → Validation → Feature Engineering → Baseline/ML → Explainability → Scenario Engine → API/Dashboard`

## Engineering principles

1. Evidence before modeling
2. Baseline before complexity
3. Reproducibility
4. Explainability
5. No false precision
6. Decision support, not autonomous control

## Development status

**Day 15 — resource-level groundwater acquisition and Belagavi spatial inventory review implemented**

Current flow:

`Open-Meteo → raw/reanalysis → canonical observations → daily inputs → quality profile → leakage-safe features → rule-based stress index`

Day 13 added station-coordinate edge-case handling and a timezone-checked daily coverage comparison. The NWDP catalogue was checked, but its CSV bytes could not be retrieved in this execution environment; no real station counts or matches are claimed.

Day 14 added station metadata consistency, Belagavi district screening, city-centre distance review, and station date-coverage diagnostics. The current NWDP catalogue contains multiple separate telemetry and monthly products; they must not be merged without source reconciliation. No live CSV was downloaded, so no real station has been identified or approved.

Day 15 added exact resource IDs and isolated acquisition paths for the Department 2021–2025 telemetry CSV and the two KWRIS 2025 parts. The KWRIS resources are gated by their 'No License Provided' metadata. NWDP CSV retrieval remained unavailable in this execution environment, so no live telemetry station counts are claimed. A separate CGWB January 2023 inventory excerpt identifies Belgaum1 about 1.69 km from the pilot point; it has no exact day/time and is not a daily label.

Next: **Day 16 — obtain the Department CSV locally, run resource-specific ingestion, and crosswalk Belgaum1 only if independent well metadata supports it**




## Day 15 source resource selection and CGWB inventory excerpt

The exact Department 2021–2025 NWDP resource and separate KWRIS 2025 resources are registered in config/groundwater_source_products.json. Acquire the selected Department resource with:

    python scripts/ingest_karnataka_groundwater.py --product-id karnataka_department_telemetry_2021_2025

Each source product writes to separate output paths and records its resource ID, cadence, period and licence label. KWRIS resources marked "No License Provided" require an explicit acknowledgement flag and should not be redistributed without permission.

A separate CGWB January 2023 Belagavi inventory excerpt is retained at data/reference_candidates/cgwb_belagavi_jan_2023_inventory.jsonl. Review it with:

    python scripts/review_groundwater_inventory_candidates.py --input data/reference_candidates/cgwb_belagavi_jan_2023_inventory.jsonl --study-area belagavi_city_pilot

The Belgaum1 site is spatial context only; no exact day/time or telemetry crosswalk is available. See the [Day 15 acquisition and evidence notes](docs/day15-groundwater-acquisition.md).

## Belagavi groundwater station review (Day 14)

After ingesting a downloaded groundwater CSV, run:

    python scripts/review_groundwater_stations.py --input data/processed/reference/karnataka_groundwater.jsonl --study-area belagavi_city_pilot

The report shows station metadata consistency, district classification, proximity to the city reference coordinate, and date coverage. Nearby stations remain manual-review candidates; the script does not approve stations or merge groundwater with weather. See the [Day 14 station review protocol](docs/belagavi-station-suitability-day14.md).

## Belagavi daily coverage audit (Day 13)

After acquiring the live 2025 weather and Karnataka groundwater files, compare complete daily date coverage without merging measurement values:

    python scripts/audit_belagavi_data_coverage.py --weather-daily data/processed/belagavi_city_pilot/daily/2025-01-01_2025-12-31.jsonl --groundwater-daily data/processed/reference/karnataka_groundwater_daily.jsonl

The report requires both series to use Asia/Kolkata. It reports overlapping station-days, sufficient groundwater days, and gaps inside observed date spans. It performs no join and does not approve a reference target. See [the Day 13 coverage and acquisition notes](docs/belagavi-data-coverage-day13.md).

## Belagavi pilot study area (Day 12)

The first Karnataka pilot configuration is Belagavi city at 15.8521° N, 74.5045° E, using the official Belagavi Cantonment Board city-map reference. This coordinate is a representative weather-request point, not a groundwater well location.

Run the study-area preflight:

    python scripts/check_study_area_readiness.py --study-area belagavi_city_pilot

Acquire 2025 hourly historical weather with India local time:

    python scripts/ingest_historical_weather.py --location belagavi_city_pilot --start-date 2025-01-01 --end-date 2025-12-31

The ERA5 model is selected for the current five-variable input contract; it is a roughly 25 km reanalysis grid estimate, not site-station truth. The ingestion code now preserves timezone-aware local timestamps rather than relabelling them as UTC. No automatic groundwater-weather join is performed.

See [the Belagavi pilot study-area protocol](docs/study-area-belagavi.md).

## Groundwater daily summaries and alignment audit (Day 11)

    python scripts/prepare_groundwater_alignment.py --input data/processed/reference/karnataka_groundwater.jsonl

The script groups readings by Asia/Kolkata local date, retains incomplete days with explicit coverage flags, and calculates station-to-weather-location distance candidates. It does not automatically join observations. The Day 11 alignment flow was initially tested against a neutral demo coordinate. Day 12 then configured Belagavi as the selected pilot; the coordinate remains a representative city weather-request point, not a groundwater well.

See [the alignment protocol](docs/groundwater-weather-alignment.md).

## Karnataka groundwater acquisition and quality review (Day 10)

Dataset: [Karnataka Ground Water Department telemetry on NWDP](https://nwdp.nwic.gov.in/en/dataset/ground-water-level-telemetry-hourly-karnataka-ground-water-department).

Run the streaming acquisition, normalization, and quality report:

    python scripts/ingest_karnataka_groundwater.py

For a CSV already on disk, process offline:

    python scripts/ingest_karnataka_groundwater.py --input <local.csv> --limit 1000

The pipeline preserves provider-native CSV in the Git-ignored raw layer, computes SHA-256, normalizes valid rows to the reference-target contract, quarantines rejected rows, and reports coverage, duplicate station/timestamp records, coordinates, time range, and measurement range. Naive timestamps default to Asia/Kolkata; that assumption is retained in each record for review.

These observations are candidate hydrological context, not ground truth for the composite surface water-stress index. See [the acquisition and quality-review protocol](docs/karnataka-groundwater-acquisition.md).

## Reference targets and validation readiness (Day 9)

Candidate reference sources and their limits are registered in config/reference_target_registry.json. The schema and validator are documented in docs/reference-target-contract.md.

NASA SMAP is registered for component-level soil-moisture comparison, not as standalone ground truth for the full composite index. CGWB groundwater measurements provide separate hydrological context, while official drought classifications or documented field observations may become candidate outcome targets after source and methodology review.

No external reference series has been downloaded or labelled as ground truth by this step. Predictive accuracy remains unassessed until an appropriate independent target is acquired, aligned, and reviewed.

## Baseline sensitivity evaluation (Day 8)

Run the evaluation CLI with daily JSONL input and a JSON output path:

    python scripts/evaluate_water_stress_baseline.py --input <daily.jsonl> --output reports/water_stress_sensitivity.json

The report compares the default index with equal-weight, soil-moisture-emphasis, atmospheric-demand-emphasis, and alternative-threshold configurations. It summarizes score shifts and category changes, with descriptive results by chronological period where sufficient dates exist.

**Important:** the project does not yet have an independent ground-truth water-stress label. Sensitivity results are not predictive accuracy; no accuracy metrics are reported. The time-aware split implementation is a foundation for future supervised evaluation, not evidence that a predictive model has been validated.

See the [evaluation protocol](docs/evaluation-protocol.md).

## Historical ingestion

```bash
python scripts/ingest_historical_weather.py \
  --location demo_location \
  --start-date 2026-09-01 \
  --end-date 2026-09-30
```

## Quality profiling

```bash
python scripts/profile_daily_weather.py --input <daily.jsonl>
```

## Leakage-safe features

```bash
python scripts/engineer_daily_features.py \
  --input <daily.jsonl> \
  --output <features.jsonl>
```

## Water-stress baseline

```bash
python scripts/score_water_stress.py \
  --input <daily.jsonl> \
  --output <stress_scores.jsonl>
```

### Baseline components

| Component | Direction | Default weight |
| --- | --- | ---: |
| Rainfall deficit | Less rainfall → higher stress | 0.25 |
| Soil-moisture deficit | Drier soil → higher stress | 0.35 |
| Evaporative demand | Higher ET₀ → higher stress | 0.25 |
| Heat | Higher mean temperature → higher stress | 0.15 |

Each component is clamped to 0–1 and combined into a 0–100 **relative screening index**. Scores are not drought probabilities and are not calibrated operational thresholds. The defaults are transparent assumptions for a first baseline; local validation and domain input are required before decision use.

All committed fixtures are synthetic and used for deterministic tests. Live provider access occurs when ingestion commands are run.
