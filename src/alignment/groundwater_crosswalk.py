"""Review-only crosswalk between inventory sites and telemetry stations.

This module compares identity clues, administrative metadata and coordinates.
It never approves a crosswalk or creates a time-series join.
"""
from __future__ import annotations

import re
from math import isfinite
from typing import Any

from src.features.groundwater_alignment import haversine_km


def _key(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _district_key(value: Any) -> str:
    value_key = _key(value)
    return "belagavi" if value_key in {"belgaum", "belagavi"} else value_key


def _values(metadata: dict[str, Any], field: str) -> set[str]:
    raw = metadata.get(field, [])
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return set()
    return {_key(value) for value in raw if _key(value)}


def _valid_coordinate(value: Any, lower: float, upper: float) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and isfinite(float(value))
        and lower <= float(value) <= upper
    )


def _proximity_band(
    distance_km: float | None,
    *,
    co_location_km: float,
    nearby_km: float,
    local_proximity_km: float,
) -> str:
    if distance_km is None:
        return "distance_unavailable"
    if distance_km <= co_location_km:
        return f"co_located_le_{co_location_km:g}km"
    if distance_km <= nearby_km:
        return f"nearby_le_{nearby_km:g}km"
    if distance_km <= local_proximity_km:
        return f"local_le_{local_proximity_km:g}km"
    return f"beyond_{local_proximity_km:g}km"


def audit_inventory_telemetry_crosswalk(
    inventory_report: dict[str, Any],
    telemetry_report: dict[str, Any],
    *,
    co_location_km: float = 0.25,
    nearby_km: float = 1.0,
    local_proximity_km: float = 5.0,
    top_candidates: int = 5,
) -> dict[str, Any]:
    """Compare each inventory site with telemetry stations without approving a match."""
    thresholds = (co_location_km, nearby_km, local_proximity_km)
    if any(
        isinstance(value, bool) or not isinstance(value, (int, float))
        or not isfinite(float(value)) or value <= 0
        for value in thresholds
    ):
        raise ValueError("distance thresholds must be positive finite numbers")
    if not co_location_km <= nearby_km <= local_proximity_km:
        raise ValueError("distance thresholds must satisfy co_location <= nearby <= local")
    if isinstance(top_candidates, bool) or not isinstance(top_candidates, int) or top_candidates < 1:
        raise ValueError("top_candidates must be a positive integer")

    inventory_rows = inventory_report.get("candidates")
    telemetry_rows = telemetry_report.get("stations")
    if not isinstance(inventory_rows, list) or not isinstance(telemetry_rows, list):
        raise ValueError("reports must contain candidates and stations lists")
    if any(not isinstance(row, dict) for row in inventory_rows + telemetry_rows):
        raise ValueError("candidate and station entries must be JSON objects")

    comparisons: list[dict[str, Any]] = []
    for inventory_index, inventory in enumerate(inventory_rows, start=1):
        site_id = str(inventory.get("record_id") or "").strip()
        if not site_id:
            raise ValueError(f"inventory candidate {inventory_index} is missing record_id")
        site_name = _key(inventory.get("site_name"))
        site_village = _key(inventory.get("village"))
        site_district = _district_key(inventory.get("district"))
        site_lat, site_lon = inventory.get("latitude"), inventory.get("longitude")
        if not _valid_coordinate(site_lat, -90, 90) or not _valid_coordinate(site_lon, -180, 180):
            raise ValueError(f"inventory candidate {site_id} has invalid coordinates")

        pair_rows: list[dict[str, Any]] = []
        exact_identifier_count = 0
        exact_name_count = 0
        same_village_count = 0
        same_district_count = 0
        within_local_count = 0
        within_nearby_count = 0
        co_located_count = 0

        for station_index, station in enumerate(telemetry_rows, start=1):
            station_id = str(station.get("station_location_id") or "").strip()
            if not station_id:
                raise ValueError(f"telemetry station {station_index} is missing station_location_id")
            metadata = station.get("metadata_values") or {}
            if not isinstance(metadata, dict):
                raise ValueError(f"telemetry station {station_id} metadata_values must be an object")
            coordinate = station.get("coordinate") or {}
            if not isinstance(coordinate, dict):
                raise ValueError(f"telemetry station {station_id} coordinate must be an object")

            station_lat = coordinate.get("latitude")
            station_lon = coordinate.get("longitude")
            distance = None
            if _valid_coordinate(station_lat, -90, 90) and _valid_coordinate(station_lon, -180, 180):
                distance = haversine_km(
                    float(site_lat), float(site_lon), float(station_lat), float(station_lon)
                )

            identifier_match = _key(site_id) == _key(station_id)
            station_names = _values(metadata, "station_name")
            station_names |= _values(metadata, "station_code")
            name_match = bool(site_name) and site_name in station_names
            village_values = _values(metadata, "village") | _values(metadata, "gp_name")
            village_match = bool(site_village) and site_village in village_values
            raw_districts = metadata.get("district", [])
            if isinstance(raw_districts, str):
                raw_districts = [raw_districts]
            district_values = {_district_key(value) for value in raw_districts}
            district_match = bool(site_district) and site_district in district_values

            exact_identifier_count += int(identifier_match)
            exact_name_count += int(name_match)
            same_village_count += int(village_match)
            same_district_count += int(district_match)
            if distance is not None:
                co_located_count += int(distance <= co_location_km)
                within_nearby_count += int(distance <= nearby_km)
                within_local_count += int(distance <= local_proximity_km)

            identity_signal = identifier_match or name_match
            pair_rows.append({
                "station_location_id": station_id,
                "source_product_id": station.get("source_product_id"),
                "station_screening_status": station.get("screening_status"),
                "distance_km": round(distance, 4) if distance is not None else None,
                "proximity_band": _proximity_band(
                    distance,
                    co_location_km=co_location_km,
                    nearby_km=nearby_km,
                    local_proximity_km=local_proximity_km,
                ),
                "exact_identifier_match": identifier_match,
                "exact_station_name_or_code_match": name_match,
                "same_village_or_gp_name": village_match,
                "same_district": district_match,
                "local_date_start": station.get("local_date_start"),
                "local_date_end": station.get("local_date_end"),
                "identity_signal_requires_source_verification": identity_signal,
                "automatic_crosswalk_approved": False,
            })

        pair_rows.sort(key=lambda row: (
            not row["identity_signal_requires_source_verification"],
            row["distance_km"] is None,
            row["distance_km"] if row["distance_km"] is not None else float("inf"),
            row["station_location_id"],
            row["source_product_id"] or "",
        ))

        if not telemetry_rows:
            status = "no_telemetry_station_inventory_available"
        elif exact_identifier_count or exact_name_count or co_located_count:
            status = "possible_identity_candidate_manual_verification_required"
        elif within_local_count:
            status = "spatial_candidates_found_identity_unverified"
        else:
            status = "no_station_within_configured_local_distance"

        temporal_status = (
            "not_assessable_inventory_has_no_exact_timestamp"
            if not inventory.get("observation_timestamp")
            else "inventory_timestamp_requires_timezone_and_date_semantics_review"
        )
        comparisons.append({
            "inventory_record_id": site_id,
            "inventory_site_name": inventory.get("site_name"),
            "inventory_source_product_id": inventory.get("source_product_id"),
            "inventory_period_label": inventory.get("period_label"),
            "inventory_temporal_status": inventory.get("temporal_status"),
            "telemetry_crosswalk_review_status": status,
            "telemetry_station_count_compared": len(telemetry_rows),
            "exact_identifier_match_count": exact_identifier_count,
            "exact_station_name_or_code_match_count": exact_name_count,
            "same_village_or_gp_count": same_village_count,
            "same_district_count": same_district_count,
            "stations_within_co_location_threshold": co_located_count,
            "stations_within_nearby_threshold": within_nearby_count,
            "stations_within_local_proximity_threshold": within_local_count,
            "temporal_comparability_status": temporal_status,
            "top_review_candidates": pair_rows[:top_candidates],
            "crosswalk_approved": False,
            "weather_join_created": False,
            "review_requirements": [
                "Verify the station code and inventory site ID against the original publisher records; matching text alone is not proof of identity.",
                "Confirm well construction, aquifer and screened interval, measuring-point datum, sensor history and source-product identity.",
                "Confirm the exact observation date/time and timezone before any temporal comparison.",
                "Treat distance bands as screening aids only; do not widen them to force a match.",
            ],
        })

    return {
        "report_version": "1.0",
        "inventory_record_count": len(inventory_rows),
        "telemetry_station_count": len(telemetry_rows),
        "distance_thresholds_km": {
            "co_location": float(co_location_km),
            "nearby": float(nearby_km),
            "local_proximity": float(local_proximity_km),
        },
        "inventory_crosswalk_reviews": comparisons,
        "crosswalk_approved_count": 0,
        "automatic_crosswalk_performed": False,
        "weather_join_created": False,
        "interpretation": (
            "This report prioritizes evidence for human review. Coordinates, names and "
            "administrative labels can identify candidates but cannot establish that two "
            "records describe the same physical well. No station identity was approved and "
            "no time-series or weather join was created."
        ),
    }
