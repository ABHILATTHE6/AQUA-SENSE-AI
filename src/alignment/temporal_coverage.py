"""Conservative temporal coverage comparison for groundwater and weather daily data."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any


def _parse_day(value: Any, *, source: str, row_number: int) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{source} row {row_number} date must be an ISO YYYY-MM-DD string")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"{source} row {row_number} has invalid date: {value!r}"
        ) from exc
    if parsed.isoformat() != value:
        raise ValueError(f"{source} row {row_number} date must use YYYY-MM-DD")
    return parsed


def _span_summary(days: set[date]) -> dict[str, Any]:
    if not days:
        return {
            "start_date": None,
            "end_date": None,
            "observed_day_count": 0,
            "calendar_day_count": 0,
            "missing_days_inside_span": 0,
        }
    first, last = min(days), max(days)
    calendar_days = (last - first).days + 1
    return {
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "observed_day_count": len(days),
        "calendar_day_count": calendar_days,
        "missing_days_inside_span": calendar_days - len(days),
    }


def build_temporal_coverage_report(
    weather_daily_records: list[dict[str, Any]],
    groundwater_daily_records: list[dict[str, Any]],
    *,
    weather_location_id: str,
    timezone_name: str = "Asia/Kolkata",
) -> dict[str, Any]:
    """Compare date coverage only; never merge weather and groundwater values.

    Weather rows must be complete daily aggregates produced by daily_weather.
    Groundwater rows must be station-day summaries. Both calendars must already
    use the same explicit timezone before this report is built.
    """
    if not weather_location_id.strip():
        raise ValueError("weather_location_id must be non-empty")
    if not timezone_name.strip():
        raise ValueError("timezone_name must be non-empty")

    weather_days: set[date] = set()
    seen_weather: set[tuple[str, date]] = set()
    for index, row in enumerate(weather_daily_records, start=1):
        location_id = str(row.get("location_id", "")).strip()
        if not location_id:
            raise ValueError(f"weather row {index} is missing location_id")
        if location_id != weather_location_id:
            continue
        day = _parse_day(row.get("date"), source="weather", row_number=index)
        if row.get("calendar_timezone") != timezone_name:
            raise ValueError(
                f"weather row {index} timezone does not match requested {timezone_name}"
            )
        if row.get("complete_hourly_day") is not True:
            raise ValueError(f"weather row {index} is not marked as a complete hourly day")
        key = (location_id, day)
        if key in seen_weather:
            raise ValueError(f"duplicate weather day for {location_id}: {day.isoformat()}")
        seen_weather.add(key)
        weather_days.add(day)

    groundwater_by_station: dict[str, dict[date, str]] = defaultdict(dict)
    for index, row in enumerate(groundwater_daily_records, start=1):
        station_id = str(row.get("location_id", "")).strip()
        if not station_id:
            raise ValueError(f"groundwater row {index} is missing location_id")
        day = _parse_day(row.get("date"), source="groundwater", row_number=index)
        if row.get("timezone") != timezone_name:
            raise ValueError(
                f"groundwater row {index} timezone does not match requested {timezone_name}"
            )
        status = row.get("daily_summary_status")
        if status not in {"sufficient_observations", "insufficient_observations"}:
            raise ValueError(f"groundwater row {index} has an unknown daily summary status")
        if day in groundwater_by_station[station_id]:
            raise ValueError(
                f"duplicate groundwater day for {station_id}: {day.isoformat()}"
            )
        groundwater_by_station[station_id][day] = status

    weather_span = _span_summary(weather_days)
    station_reports = []
    for station_id, day_status in sorted(groundwater_by_station.items()):
        station_days = set(day_status)
        shared_days = station_days & weather_days
        sufficient_shared_days = {
            day for day in shared_days
            if day_status[day] == "sufficient_observations"
        }
        station_span = _span_summary(station_days)
        in_span_weather_days = {
            day for day in weather_days
            if min(station_days) <= day <= max(station_days)
        } if station_days else set()
        calendar_span = station_span["calendar_day_count"]
        weather_span_coverage = (
            100.0 * len(in_span_weather_days) / calendar_span
            if calendar_span else 0.0
        )
        overlap_pct = 100.0 * len(shared_days) / len(station_days) if station_days else 0.0

        if not shared_days:
            status = "no_temporal_overlap"
        elif len(shared_days) < len(station_days):
            status = "partial_temporal_overlap"
        else:
            status = "full_station_date_overlap"

        station_reports.append({
            "station_location_id": station_id,
            "temporal_status": status,
            "groundwater_day_count": len(station_days),
            "groundwater_span": station_span,
            "groundwater_days_with_weather": len(shared_days),
            "groundwater_days_with_weather_pct": round(overlap_pct, 2),
            "sufficient_groundwater_days_with_weather": len(sufficient_shared_days),
            "weather_days_inside_groundwater_span": len(in_span_weather_days),
            "groundwater_span_weather_calendar_coverage_pct": round(
                weather_span_coverage, 2
            ),
            "shared_start_date": min(shared_days).isoformat() if shared_days else None,
            "shared_end_date": max(shared_days).isoformat() if shared_days else None,
            "automatic_join_performed": False,
        })

    return {
        "report_version": "1.0",
        "weather_location_id": weather_location_id,
        "timezone": timezone_name,
        "weather_coverage": weather_span,
        "groundwater_station_count": len(station_reports),
        "stations": station_reports,
        "automatic_join_performed": False,
        "interpretation": (
            "Date overlap is a coverage screen, not proof of spatial equivalence, "
            "measurement-datum compatibility, target independence, or causal linkage. "
            "No weather-groundwater merge was created."
        ),
    }
