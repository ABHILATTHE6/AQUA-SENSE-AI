"""Station-day temporal coverage and descriptive reliability screening."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any


def _local_date(value: Any, row_number: int, timezone_name: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"row {row_number} observed_at must be a timestamp string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"row {row_number} has an invalid observed_at timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"row {row_number} observed_at must include a timezone")
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        return parsed.astimezone(ZoneInfo(timezone_name)).date()
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown reporting timezone: {timezone_name}") from exc


def _longest_run(days: list[date]) -> int:
    longest = current = 0
    previous = None
    for day in days:
        current = current + 1 if previous and day == previous + timedelta(days=1) else 1
        longest = max(longest, current)
        previous = day
    return longest


def profile_groundwater_temporal_reliability(records: list[dict[str, Any]], *,
        timezone_name: str = "Asia/Kolkata") -> dict[str, Any]:
    """Report unique observed days, monthly availability and consecutive-day runs."""
    if not isinstance(timezone_name, str) or not timezone_name.strip():
        raise ValueError("timezone_name must be non-empty")
    grouped: dict[tuple[str, str], list[date]] = defaultdict(list)
    for index, row in enumerate(records, start=1):
        station = str(row.get("location_id") or "").strip()
        if not station:
            raise ValueError(f"row {index} is missing location_id")
        metadata = row.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise ValueError(f"row {index} metadata must be an object")
        if row.get("target_variable") != "groundwater_depth_m" or row.get("unit") != "m":
            raise ValueError(f"row {index} is not groundwater depth measured in metres")
        value = row.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise ValueError(f"row {index} has an invalid groundwater depth")
        product = str(metadata.get("source_product_id") or "unspecified_product")
        grouped[(product, station)].append(_local_date(row.get("observed_at"), index, timezone_name))
    reports = []
    for (product, station), raw_days in sorted(grouped.items()):
        days = sorted(set(raw_days))
        first, last = days[0], days[-1]
        span, observed = (last - first).days + 1, len(days)
        coverage = round(100.0 * observed / span, 2)
        monthly_counts = Counter(day.strftime("%Y-%m") for day in days)
        monthly, cursor = [], date(first.year, first.month, 1)
        end_month = date(last.year, last.month, 1)
        while cursor <= end_month:
            nxt = date(cursor.year + 1, 1, 1) if cursor.month == 12 else date(cursor.year, cursor.month + 1, 1)
            key = cursor.strftime("%Y-%m")
            total_days, count = (nxt - cursor).days, monthly_counts[key]
            monthly.append({"month": key, "observed_day_count": count,
                "calendar_day_count": total_days,
                "observed_day_coverage_pct": round(100.0 * count / total_days, 2)})
            cursor = nxt
        if observed < 14:
            band = "insufficient_history_for_screening"
        elif coverage >= 90:
            band = "high_observed_day_coverage"
        elif coverage >= 70:
            band = "moderate_observed_day_coverage"
        elif coverage >= 40:
            band = "low_observed_day_coverage"
        else:
            band = "very_low_observed_day_coverage"
        reports.append({
            "source_product_id": product, "station_location_id": station,
            "record_count": len(raw_days), "unique_observed_day_count": observed,
            "duplicate_same_day_row_count": len(raw_days) - observed,
            "date_start": first.isoformat(), "date_end": last.isoformat(),
            "calendar_span_days": span, "missing_calendar_days_inside_span": span - observed,
            "observed_day_coverage_pct": coverage,
            "longest_consecutive_observed_day_run": _longest_run(days),
            "monthly_coverage": monthly, "descriptive_reliability_band": band,
            "automatic_station_approval": False,
            "review_note": "Calendar-day coverage is not sensor uptime or proof of six-hourly completeness. Review interval diagnostics, source schedules, station metadata and measurement quality.",
        })
    bands = Counter(row["descriptive_reliability_band"] for row in reports)
    return {"report_version": "1.0", "timezone": timezone_name,
        "input_record_count": len(records), "station_product_pair_count": len(reports),
        "reliability_band_counts": dict(sorted(bands.items())), "stations": reports,
        "automatic_station_ranking": False, "automatic_station_approval": False,
        "data_imputed": False,
        "interpretation": "Descriptive temporal screening only; no station identity, calibration, well equivalence or model-target suitability is established."}
