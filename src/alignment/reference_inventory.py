"""Spatial-only screening for dated groundwater monitoring inventory excerpts."""

from __future__ import annotations

import re
from math import isfinite
from typing import Any

from src.features.groundwater_alignment import haversine_km


def _district_key(value: str) -> str:
    key = re.sub(r"[^a-z]", "", value.casefold())
    return "belagavi" if key == "belgaum" else key


def _finite_coordinate(value: Any, lower: float, upper: float) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and isfinite(float(value))
        and lower <= float(value) <= upper
    )


def review_reference_inventory_candidates(
    records: list[dict[str, Any]],
    study_area: dict[str, Any],
    *,
    candidate_radius_km: float | None = None,
    district_aliases: tuple[str, ...] = ("Belagavi", "Belgaum"),
) -> dict[str, Any]:
    """Assess location proximity without pretending an inventory is time-series data.

    Inventory excerpts can carry a period label but no exact observation timestamp.
    Such rows are not eligible for daily joins or model labels.
    """
    latitude = study_area.get("latitude")
    longitude = study_area.get("longitude")
    if not _finite_coordinate(latitude, -90, 90) or not _finite_coordinate(
        longitude, -180, 180
    ):
        raise ValueError("study-area coordinates are invalid")

    radius = (
        float(candidate_radius_km)
        if candidate_radius_km is not None
        else float(study_area.get("groundwater_station_candidate_radius_km", 15.0))
    )
    if not isfinite(radius) or radius <= 0:
        raise ValueError("candidate_radius_km must be positive and finite")

    target_districts = {_district_key(value) for value in district_aliases}
    candidates = []
    for row_number, record in enumerate(records, start=1):
        site_id = str(record.get("record_id") or record.get("site_name") or "").strip()
        if not site_id:
            raise ValueError(f"inventory row {row_number} is missing record_id/site_name")
        row_lat, row_lon = record.get("latitude"), record.get("longitude")
        if not _finite_coordinate(row_lat, -90, 90) or not _finite_coordinate(
            row_lon, -180, 180
        ):
            raise ValueError(f"inventory row {row_number} has invalid coordinates")

        district = str(record.get("district") or "").strip()
        district_match = bool(district) and _district_key(district) in target_districts
        distance = haversine_km(
            float(latitude), float(longitude), float(row_lat), float(row_lon)
        )
        within_radius = distance <= radius
        exact_timestamp = record.get("observed_at")
        period_label = record.get("period_label")

        if not district:
            status = "district_metadata_missing"
        elif not district_match:
            status = "outside_belagavi_district"
        elif within_radius:
            status = "belagavi_city_radius_spatial_candidate"
        else:
            status = "belagavi_district_outside_city_radius"

        if exact_timestamp:
            temporal_status = "timestamp_present_requires_validation"
        elif period_label:
            temporal_status = "period_label_only_no_exact_timestamp"
        else:
            temporal_status = "no_temporal_reference"

        value = record.get("water_level_m_bgl")
        if value is not None and (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(float(value))
            or value < 0
        ):
            raise ValueError(f"inventory row {row_number} has invalid water_level_m_bgl")

        candidates.append({
            "record_id": site_id,
            "source_product_id": record.get("source_product_id"),
            "source": record.get("source"),
            "site_name": record.get("site_name"),
            "well_site_type": record.get("well_site_type"),
            "district": district or None,
            "block": record.get("block"),
            "village": record.get("village"),
            "period_label": period_label,
            "observation_timestamp": exact_timestamp,
            "temporal_status": temporal_status,
            "latitude": float(row_lat),
            "longitude": float(row_lon),
            "distance_from_study_area_km": round(distance, 4),
            "candidate_radius_km": radius,
            "within_candidate_radius": within_radius,
            "water_level_m_bgl": float(value) if value is not None else None,
            "spatial_screening_status": status,
            "telemetry_station_crosswalk_status": record.get(
                "telemetry_station_crosswalk_status", "not_crosswalked"
            ),
            "eligible_for_daily_weather_join": False,
            "eligible_as_daily_model_target": False,
            "review_notes": [
                "A city-reference distance is a spatial discovery screen, not proof of well identity or aquifer equivalence.",
                "A period label without an exact timestamp cannot be joined to daily weather.",
                "Crosswalk this inventory site to a telemetry station only using verified station codes, coordinates and well metadata.",
            ],
        })

    return {
        "report_version": "1.0",
        "study_area": {
            "study_area_id": study_area.get("study_area_id"),
            "name": study_area.get("name"),
            "latitude": float(latitude),
            "longitude": float(longitude),
            "timezone": study_area.get("timezone"),
        },
        "candidate_radius_km": radius,
        "inventory_record_count": len(records),
        "spatial_candidate_count": sum(
            row["spatial_screening_status"] == "belagavi_city_radius_spatial_candidate"
            for row in candidates
        ),
        "exact_timestamp_count": sum(
            row["observation_timestamp"] is not None for row in candidates
        ),
        "daily_join_created": False,
        "candidates": candidates,
        "interpretation": (
            "Inventory records are spatial context only unless exact date, well identity, "
            "measurement datum and source-quality evidence are established. No observation "
            "was merged with weather and no model target was approved."
        ),
    }
