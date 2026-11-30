"""Resource-level provenance registry for Karnataka groundwater sources."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class GroundwaterSourceRegistryError(ValueError):
    """Raised when a registered groundwater product is missing or ambiguous."""


DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parents[2] / "config" / "groundwater_source_products.json"


def load_source_registry(path: str | Path = DEFAULT_REGISTRY_PATH) -> dict[str, Any]:
    """Load and validate the resource-level source registry."""
    source_path = Path(path)
    try:
        registry = json.loads(source_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GroundwaterSourceRegistryError(
            f"could not read source registry {source_path}: {exc}"
        ) from exc

    products = registry.get("products")
    if not isinstance(products, list) or not products:
        raise GroundwaterSourceRegistryError("source registry must contain a non-empty products list")

    seen: set[str] = set()
    for index, product in enumerate(products, start=1):
        if not isinstance(product, dict):
            raise GroundwaterSourceRegistryError(f"product entry {index} must be an object")
        product_id = product.get("product_id")
        if not isinstance(product_id, str) or not product_id.strip():
            raise GroundwaterSourceRegistryError(f"product entry {index} has no product_id")
        if product_id in seen:
            raise GroundwaterSourceRegistryError(f"duplicate product_id: {product_id}")
        seen.add(product_id)
        for field in ("dataset_url", "resource_page_url", "download_url"):
            value = product.get(field)
            if not isinstance(value, str) or not value.startswith("https://"):
                raise GroundwaterSourceRegistryError(
                    f"{product_id} must define an HTTPS {field}"
                )
        resource_id = product.get("resource_id")
        if not isinstance(resource_id, str) or not resource_id.strip():
            raise GroundwaterSourceRegistryError(
                f"{product_id} must define a non-empty resource_id"
            )
        for field in ("cadence", "period", "publisher_label", "licence_status"):
            if not isinstance(product.get(field), str) or not product[field].strip():
                raise GroundwaterSourceRegistryError(
                    f"{product_id} must define {field}"
                )
    return registry


def resolve_source_product(
    product_id: str,
    *,
    registry_path: str | Path = DEFAULT_REGISTRY_PATH,
    acknowledge_no_license: bool = False,
) -> dict[str, Any]:
    """Return one exact resource entry without mixing adjacent periods/products."""
    registry = load_source_registry(registry_path)
    matches = [
        item for item in registry["products"]
        if item["product_id"] == product_id
    ]
    if len(matches) != 1:
        raise GroundwaterSourceRegistryError(
            f"unknown or ambiguous groundwater product_id: {product_id}"
        )
    product = dict(matches[0])
    licence = product["licence_status"].strip().casefold()
    if "no license provided" in licence and not acknowledge_no_license:
        raise GroundwaterSourceRegistryError(
            f"{product_id} has portal licence status \"{product['licence_status']}\"; "
            "inspect the resource terms and pass --acknowledge-no-license only after "
            "reviewing permission to use it"
        )
    return product
