"""Evidence-based station metadata review for the Belagavi groundwater pilot."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timezone as dt_timezone
from math import isclose, isfinite
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.features.groundwater_alignment import haversine_km

METADATA_FIELDS = (
    "station_name", "station_code", "district", "tehsil", "block",
    "village", "gp_name", "basin", "sub_basin", "agency", "elevation_msl_m",
    "source_product_id", "dataset_url", "download_url",
)


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _valid_coordinate(value: Any, lower: float, upper: float) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and isfinite(float(value))
        and lower <= float(value) <= upper
    )


def _district_key(value: str) -> str:
    key = re.sub(r"[^a-z]", "", value.casefold())
    return "belagavi" if key == "belgaum" else key


def _parse_timestamp(value: Any, *, station_id: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"station {station_id} has a non-string observed_at value")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            f"station {station_id} has an invalid timestamp: {value!r}"
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(
            f"station {station_id} has a timezone-naive timestamp; review source timezone first"
        )
    return parsed


def _source_product_id(record: dict[str, Any]) -> str:
    metadata = record.get("metadata") or {}
    explicit = _clean(metadata.get("source_product_id"))
    if explicit:
        return explicit
    dataset_url = _clean(metadata.get("dataset_url"))
    if dataset_url:
        return dataset_url.rstrip("/").rsplit("/", 1)[-1] if "://" in dataset_url else dataset_url
    return "unspecified_product"


def _metadata_values(records: list[dict[str, Any]]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for field in METADATA_FIELDS:
        values = sorted({
            value
            for record in records
            if (value := _clean((record.get("metadata") or {}).get(field))) is not None
        })
        if values:
            result[field] = values
    return result


def review_groundwater_stations(
    records: list[dict[str, Any]],
    study_area: dict[str, Any],
    *,
    candidate_radius_km: float | None = None,
    timezone_name: str | None = None,
    district_aliases: tuple[str, ...] = ("Belagavi", "Belgaum"),
) -> dict[str, Any]:
    """Summarize station identity, metadata consistency, geography and date coverage.

    The result is a screening report, not an automated station approval or join.
    """
    required = ("study_area_id", "name", "latitude", "longitude", "timezone")
    missing = [field for field in required if field not in study_area]
    if missing:
        raise ValueError(f"study area is missing required fields: {', '.join(missing)}")

    latitude, longitude = study_area["latitude"], study_area["longitude"]
    if not _valid_coordinate(latitude, -90, 90) or not _valid_coordinate(
        longitude, -180, 180
    ):
        raise ValueError("study-area coordinates are outside valid ranges")

    timezone = timezone_name or str(study_area["timezone"])
    try:
        local_zone = ZoneInfo(timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown review timezone: {timezone}") from exc

    radius = (
        float(candidate_radius_km)
        if candidate_radius_km is not None
        else float(study_area.get("groundwater_station_candidate_radius_km", 15.0))
    )
    if not isfinite(radius) or radius <= 0:
        raise ValueError("candidate_radius_km must be positive and finite")

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for index, record in enumerate(records, start=1):
        station_id = _clean(record.get("location_id"))
        if station_id is None:
            raise ValueError(f"groundwater row {index} is missing location_id")
        if record.get("target_variable") != "groundwater_depth_m":
            raise ValueError(f"groundwater row {index} is not groundwater_depth_m")
        if record.get("unit") != "m":
            raise ValueError(f"groundwater row {index} must use metres")
        value = record.get("value")
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(float(value))
            or value < 0
        ):
            raise ValueError(f"groundwater row {index} has an invalid depth value")
        source_product_id = _source_product_id(record)
        grouped[(source_product_id, station_id)].append(record)

    target_districts = {_district_key(value) for value in district_aliases}
    station_reports: list[dict[str, Any]] = []

    for (source_product_id, station_id), station_records in sorted(grouped.items()):
        metadata = _metadata_values(station_records)
        districts = metadata.get("district", [])
        district_keys = {_district_key(value) for value in districts}
        district_conflict = len(district_keys) > 1
        matching_district = len(district_keys) == 1 and district_keys.issubset(
            target_districts
        )

        coordinate_pairs: list[tuple[float, float]] = []
        rows_missing_coordinates = 0
        for record in station_records:
            record_metadata = record.get("metadata") or {}
            lat, lon = record_metadata.get("latitude"), record_metadata.get("longitude")
            if not _valid_coordinate(lat, -90, 90) or not _valid_coordinate(
                lon, -180, 180
            ):
                rows_missing_coordinates += 1
                continue
            point = (float(lat), float(lon))
            if not any(
                isclose(point[0], old[0], abs_tol=0.0001)
                and isclose(point[1], old[1], abs_tol=0.0001)
                for old in coordinate_pairs
            ):
                coordinate_pairs.append(point)

        coordinate_conflict = len(coordinate_pairs) > 1
        station_coordinates = coordinate_pairs[0] if len(coordinate_pairs) == 1 else None
        distance = None
        within_radius = False
        if station_coordinates is not None:
            distance = haversine_km(
                float(latitude), float(longitude),
                station_coordinates[0], station_coordinates[1],
            )
            within_radius = distance <= radius

        parsed_times = [
            _parse_timestamp(record.get("observed_at"), station_id=station_id)
            for record in station_records
        ]
        local_times = [value.astimezone(local_zone) for value in parsed_times]
        local_days = sorted({value.date() for value in local_times})
        calendar_span_days = (
            (local_days[-1] - local_days[0]).days + 1 if local_days else 0
        )
        observed_days = len(local_days)
        day_counts: dict[str, int] = defaultdict(int)
        seen_timestamps: set[str] = set()
        duplicate_timestamps = 0
        for local_time in local_times:
            day_counts[local_time.date().isoformat()] += 1
        for observed in parsed_times:
            timestamp_utc = observed.astimezone(dt_timezone.utc).isoformat()
            if timestamp_utc in seen_timestamps:
                duplicate_timestamps += 1
            seen_timestamps.add(timestamp_utc)

        daily_counts = list(day_counts.values())
        coordinate_missing_all = station_coordinates is None and not coordinate_conflict
        if coordinate_conflict or district_conflict:
            status = "metadata_conflict_review_required"
        elif not districts:
            status = "district_metadata_missing"
        elif not matching_district:
            status = "outside_belagavi_district"
        elif coordinate_missing_all:
            status = "coordinates_missing_or_invalid"
        elif within_radius:
            status = "belagavi_city_radius_candidate_manual_review"
        else:
            status = "belagavi_district_outside_city_radius"

        reasons = []
        if coordinate_conflict:
            reasons.append("Station rows contain multiple coordinate pairs beyond the configured tolerance.")
        if district_conflict:
            reasons.append("Station rows contain conflicting district names.")
        if not districts:
            reasons.append("District metadata is absent.")
        elif matching_district:
            reasons.append("District metadata matches Belagavi/Belgaum.")
        else:
            reasons.append("District metadata does not match Belagavi/Belgaum.")
        if coordinate_missing_all:
            reasons.append("No valid latitude/longitude pair is available.")
        elif rows_missing_coordinates:
            reasons.append("Some rows omit or contain invalid coordinates even though a station point is available.")
        if distance is not None:
            reasons.append(
                "Distance is measured from a representative city reference point; "
                "the radius is a discovery screen, not a validated hydrological boundary."
            )
        if not metadata.get("basin"):
            reasons.append("Basin metadata is absent.")
        if "elevation_msl_m" not in metadata:
            reasons.append("A stable station elevation/RL_MSL value is not present in normalized metadata.")
        reasons.extend([
            "Aquifer/well construction and screened interval are not established by this telemetry record alone.",
            "Measurement reference/datum and sensor calibration history require source or station-inventory confirmation.",
            "Groundwater depth is hydrological context, not direct ground truth for daily surface-soil or crop stress.",
        ])

        station_reports.append({
            "source_product_id": source_product_id,
            "station_location_id": station_id,
            "screening_status": status,
            "record_count": len(station_records),
            "unique_local_day_count": observed_days,
            "local_date_start": local_days[0].isoformat() if local_days else None,
            "local_date_end": local_days[-1].isoformat() if local_days else None,
            "calendar_span_days": calendar_span_days,
            "observed_day_coverage_pct": round(
                100.0 * observed_days / calendar_span_days, 2
            ) if calendar_span_days else None,
            "observations_per_observed_day": {
                "minimum": min(daily_counts) if daily_counts else None,
                "median": median(daily_counts) if daily_counts else None,
                "maximum": max(daily_counts) if daily_counts else None,
                "six_hourly_expectation_note": (
                    "Counts are descriptive. Four readings/day is not enforced because "
                    "station transmission schedules and missingness must be inspected."
                ),
            },
            "duplicate_timestamp_count": duplicate_timestamps,
            "coordinate": {
                "latitude": station_coordinates[0] if station_coordinates else None,
                "longitude": station_coordinates[1] if station_coordinates else None,
                "distinct_valid_coordinate_pairs": len(coordinate_pairs),
                "rows_missing_or_invalid_coordinates": rows_missing_coordinates,
                "distance_from_city_reference_km": round(distance, 3) if distance is not None else None,
                "candidate_radius_km": radius,
                "within_city_reference_radius": within_radius,
            },
            "metadata_values": metadata,
            "review_reasons": reasons,
            "automatic_approval": False,
            "automatic_weather_join": False,
        })

    status_counts: dict[str, int] = defaultdict(int)
    for station in station_reports:
        status_counts[station["screening_status"]] += 1

    return {
        "report_version": "1.0",
        "study_area": {
            "study_area_id": study_area["study_area_id"],
            "name": study_area["name"],
            "latitude": float(latitude),
            "longitude": float(longitude),
            "timezone": timezone,
            "coordinate_semantics": study_area.get("coordinate_semantics"),
        },
        "screening_policy": {
            "district_aliases": list(district_aliases),
            "city_reference_radius_km": radius,
            "coordinate_consistency_tolerance_degrees": 0.0001,
            "timezone_conversion": "timestamps converted to the configured study-area timezone",
            "status_semantics": "Candidate statuses request manual review only; no status grants target approval.",
        },
        "input_summary": {
            "record_count": len(records),
            "station_product_pair_count": len(station_reports),
            "station_count": len(station_reports),
            "status_counts": dict(sorted(status_counts.items())),
            "source_ids": sorted({str(row.get("source")) for row in records if row.get("source")}),
            "dataset_urls": sorted({
                str((row.get("metadata") or {}).get("dataset_url"))
                for row in records
                if (row.get("metadata") or {}).get("dataset_url")
            }),
            "source_product_ids": sorted({_source_product_id(row) for row in records}),
        },
        "stations": station_reports,
        "ground_truth_status": "candidate_not_approved",
        "automatic_join_performed": False,
        "interpretation": (
            "This report screens metadata and observed date coverage. A city-center distance "
            "does not define the Belagavi district boundary or prove well/grid equivalence. "
            "Verify station identity, aquifer, screened interval, measuring-point datum, "
            "sensor quality, source licence, timestamp semantics and weather overlap before "
            "any paired analysis."
        ),
    }
