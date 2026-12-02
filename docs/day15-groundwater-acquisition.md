# Day 15 — Resource-Level Groundwater Acquisition & Belagavi Reference Evidence

## Outcome

Day 15 produced two evidence-backed outputs:

1. A resource-level NWDP manifest and product-isolated ingestion workflow. The selected acquisition resource is the Karnataka Department 2021–2025 six-hourly telemetry CSV, because its resource metadata labels the licence "Other (Open)". The exact resource page and URL are pinned in config/groundwater_source_products.json.
2. A separate CGWB January 2023 inventory excerpt for the Belagavi taluk site **Belgaum1**, at 15.8667° N, 74.5000° E, reported as a Dug Well with a water level of 7.09 m below ground level. Its straight-line distance from the Belagavi city reference point (15.8521° N, 74.5045° E) is approximately 1.6933 km.

The CGWB row is a real source excerpt, but it is a spatial inventory candidate only. The source PDF row does not expose an exact observation date/time. No daily join or target label is created, and no crosswalk to a Karnataka telemetry station is asserted.

## NWDP acquisition attempts

The Day 15 catalogue snapshot distinguished the following KWRIS resources. The Department product IDs and URLs were refreshed on Day 17; use config/groundwater_source_products.json as the current manifest. The current Department catalogue now has separate 2021–2025 and 2026–2030 products. The Day 15 catalogue snapshot distinguished:
- Karnataka GW Department 2021–2025 telemetry resource f6178453-cbc0-4005-98b3-8408e6dfc19a (refreshed in the December 2, 2026 catalogue), data last updated January 24, 2026, licence shown as "Other (Open)";
- KWRIS 2025 Part 1 resource 3f61f64b-0bd1-49f9-b9cf-d1623409fb38;
- KWRIS 2025 Part 2 resource 011ee100-8310-42e4-aa2d-ad04585b1e5c.

The two KWRIS 2025 resource pages report "No License Provided"; the ingestion CLI requires an explicit acknowledgement before processing either resource. It does not infer redistribution rights. The dataset page itself showed a November 30, 2026 metadata update, which is not a data coverage date.

The Department 2021–2025 download timed out. The KWRIS CSV responses were rejected by the browsing fetch path because they were text/csv; direct local retrieval also failed due to DNS resolution unavailable in this execution environment. The structured API route was not accessible. Therefore **no NWDP CSV bytes, live telemetry rows, station counts or telemetry station matches were acquired in this Day 15 run**.

## Source and product isolation

The previous connector used one hard-coded download URL and shared output names. Day 15 adds a resource-level manifest and a loader that:
- validates unique product IDs and exact HTTPS dataset/resource/download URLs;
- selects one resource ID, publisher, cadence, period and licence status at a time;
- requires a deliberate flag for resources whose metadata says "No License Provided";
- derives separate raw, normalized, rejected-row and report paths per resource;
- records resource ID, product ID, cadence, period and licence status in every normalized observation;
- rejects HTML/JSON error pages returned from a purported CSV download.

The default product remains the Department 2021–2025 telemetry resource. A separate Department 2026–2030 resource is now registered as `karnataka_department_telemetry_2026_2030`; never append it to the earlier product. KWRIS products are separately registered and never merged into either Department product.

## CGWB Belagavi spatial inventory excerpt

Source: [CGWB January 2023 water-level data PDF](https://www.cgwb.gov.in/sites/default/files/inline-files/jan_2023_data_for_website.pdf).

The extracted table columns identify state, district, taluk/block, village, site name, latitude, longitude, well-site type and water level in metres below ground level. The Belagavi entry is:
- State / district / taluk: Karnataka / Belagavi / Belagavi;
- village / site: Belgaum / Belgaum1;
- coordinates: 15.8667, 74.5000;
- well-site type: Dug Well;
- water level: 7.09 m bgl.

This is a single period-labelled site record, not an hourly telemetry station history. It establishes a nearby CGWB inventory location candidate, not proof of equivalence with the city weather grid or with any NWDP station ID. Crosswalk only after checking a station inventory or well identifier, coordinates, well construction, aquifer/screen interval, measuring-point datum and date semantics.

## Commands

Acquire the registered Department 2021–2025 resource:

    python scripts/ingest_karnataka_groundwater.py --product-id karnataka_department_telemetry_2021_2025

Process the same resource offline after downloading it manually:

    python scripts/ingest_karnataka_groundwater.py --product-id karnataka_department_telemetry_2021_2025 --input <local_department_csv>

Review normalized Department telemetry stations:

    python scripts/review_groundwater_stations.py --input data/processed/reference/karnataka_department_telemetry_2021_2025.jsonl --study-area belagavi_city_pilot

Review the CGWB inventory excerpt separately:

    python scripts/review_groundwater_inventory_candidates.py --input data/reference_candidates/cgwb_belagavi_jan_2023_inventory.jsonl --study-area belagavi_city_pilot

For KWRIS, inspect the current resource licence and then explicitly acknowledge the missing licence metadata before processing. KWRIS outputs use separate resource-specific names:

    python scripts/ingest_karnataka_groundwater.py --product-id kwris_telemetry_2025_part1 --acknowledge-no-license --input <local_kwris_part1_csv>

No automatic weather-groundwater join is implemented.


## Day 17 catalogue correction

On December 2, 2026 the live Department catalogue showed a refreshed 2021–2025 resource ID `f6178453-cbc0-4005-98b3-8408e6dfc19a` and a distinct 2026–2030 resource ID `97fc90ea-7275-436d-8202-cfcfe089c7f8`. Both individual resource pages showed licence `Other (Open)`; the 2021–2025 resource data-last-updated date remained January 24, 2026, while the 2026–2030 resource showed December 1, 2026. The exact live links and timestamps are maintained in `config/groundwater_source_products.json`.

The refreshed download was attempted, but host DNS resolution failed in the Day 17 execution environment. No telemetry bytes or records were obtained. The original Day 15 failure remains a historical record; the current product registry is the source of truth for resource IDs and URLs.
