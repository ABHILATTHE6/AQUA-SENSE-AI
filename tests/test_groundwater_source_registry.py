import json

import pytest

from src.ingestion.groundwater_source_registry import (
    GroundwaterSourceRegistryError,
    load_source_registry,
    resolve_source_product,
)


def test_selected_department_resource_has_exact_resource_and_open_label():
    registry = load_source_registry()
    product = resolve_source_product("karnataka_department_telemetry_2021_2025")
    assert product["resource_id"] == "f6178453-cbc0-4005-98b3-8408e6dfc19a"
    assert product["cadence"] == "six_hourly_telemetry"
    assert product["licence_status"] == "Other (Open)"
    assert product["download_url"].endswith("gwl_tel_6_hourly_karnataka_gw_ka_2021_2025.csv")
    assert registry["version"] == "2.1.0"


@pytest.mark.parametrize(
    "product_id",
    ["kwris_telemetry_2025_part1", "kwris_telemetry_2025_part2"],
)
def test_kwris_resource_requires_explicit_no_license_acknowledgement(product_id):
    with pytest.raises(GroundwaterSourceRegistryError, match="No License Provided"):
        resolve_source_product(product_id)
    product = resolve_source_product(product_id, acknowledge_no_license=True)
    assert product["licence_status"] == "No License Provided"


def test_unknown_product_and_duplicate_registry_ids_are_rejected(tmp_path):
    with pytest.raises(GroundwaterSourceRegistryError, match="unknown or ambiguous"):
        resolve_source_product(
            "not-registered",
            registry_path="config/groundwater_source_products.json",
        )

    path = tmp_path / "duplicate.json"
    path.write_text(json.dumps({
        "products": [
            {
                "product_id": "same", "dataset_url": "https://example.test/dataset",
                "resource_page_url": "https://example.test/resource",
                "download_url": "https://example.test/file.csv",
                "resource_id": "r1", "cadence": "six_hourly",
                "period": "2025", "publisher_label": "A",
                "licence_status": "Open",
            },
            {
                "product_id": "same", "dataset_url": "https://example.test/dataset",
                "resource_page_url": "https://example.test/resource2",
                "download_url": "https://example.test/file2.csv",
                "resource_id": "r2", "cadence": "six_hourly",
                "period": "2025", "publisher_label": "A",
                "licence_status": "Open",
            },
        ]
    }), encoding="utf-8")
    with pytest.raises(GroundwaterSourceRegistryError, match="duplicate product_id"):
        load_source_registry(path)


def test_current_department_2026_2030_resource_is_registered_separately():
    product = resolve_source_product("karnataka_department_telemetry_2026_2030")
    assert product["resource_id"] == "97fc90ea-7275-436d-8202-cfcfe089c7f8"
    assert product["period"] == "2026-2030"
    assert product["data_last_updated"] == "2026-12-01"
    assert product["licence_status"] == "Other (Open)"
    assert product["download_url"].endswith(
        "gwl_tel_6_hourly_karnataka_gw_ka_2026_2030.csv"
    )
