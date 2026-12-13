"""Descriptive telemetry interval diagnostics; never impute missing observations."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from math import isfinite
from typing import Any


def _timestamp(value: Any, row_number: int) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"row {row_number} has a non-string observed_at")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"row {row_number} has an invalid observed_at timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"row {row_number} has a timezone-naive observed_at timestamp")
    return parsed.astimezone(timezone.utc)


def profile_telemetry_intervals(
    records: list[dict[str, Any]],
    *,
    expected_interval_hours: float = 6.0,
    tolerance_minutes: float = 15.0,
    long_gap_multiplier: float = 1.5,
) -> dict[str, Any]:
    """Summarize observed intervals by source product and station.

    Six hours is a configurable diagnostic reference, not a completeness rule.
    Duplicate instants are counted, irregular intervals remain visible, and no
    missing values or timestamps are synthesized.
    """
    for name, value in (
        ("expected_interval_hours", expected_interval_hours),
        ("tolerance_minutes", tolerance_minutes),
        ("long_gap_multiplier", long_gap_multiplier),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(float(value)) or value <= 0:
            raise ValueError(f"{name} must be positive and finite")
    if tolerance_minutes >= expected_interval_hours * 60:
        raise ValueError("tolerance_minutes must be smaller than the expected interval")

    grouped: dict[tuple[str, str], list[datetime]] = defaultdict(list)
    for index, record in enumerate(records, start=1):
        station = str(record.get("location_id") or "").strip()
        if not station:
            raise ValueError(f"row {index} is missing location_id")
        metadata = record.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise ValueError(f"row {index} metadata must be an object")
        product = str(metadata.get("source_product_id") or "unspecified_product")
        if record.get("target_variable") != "groundwater_depth_m" or record.get("unit") != "m":
            raise ValueError(f"row {index} is not a groundwater-depth measurement in metres")
        grouped[(product, station)].append(_timestamp(record.get("observed_at"), index))

    expected_seconds = float(expected_interval_hours) * 3600
    tolerance_seconds = float(tolerance_minutes) * 60
    station_reports = []
    total_duplicates = 0
    total_long_gaps = 0
    total_missing_slots = 0
    for (product, station), values in sorted(grouped.items()):
        counts = Counter(values)
        unique = sorted(counts)
        duplicates = sum(count - 1 for count in counts.values())
        deltas = [(right - left).total_seconds() for left, right in zip(unique, unique[1:])]
        exact = sum(abs(delta - expected_seconds) <= tolerance_seconds for delta in deltas)
        short = sum(delta < expected_seconds - tolerance_seconds for delta in deltas)
        long_gaps = []
        irregular = 0
        missing_slots = 0
        for left, right, delta in zip(unique, unique[1:], deltas):
            if delta > expected_seconds * float(long_gap_multiplier):
                multiples = round(delta / expected_seconds)
                aligned = abs(delta - multiples * expected_seconds) <= tolerance_seconds
                missing = max(0, multiples - 1) if aligned else None
                if missing is None:
                    irregular += 1
                else:
                    missing_slots += missing
                long_gaps.append({
                    "from_utc": left.isoformat(),
                    "to_utc": right.isoformat(),
                    "gap_hours": round(delta / 3600, 3),
                    "missing_six_hour_slots_if_aligned": missing,
                    "alignment_status": "near_expected_interval_multiple" if aligned else "irregular_gap_not_counted_as_slots",
                })
        total_duplicates += duplicates
        total_long_gaps += len(long_gaps)
        total_missing_slots += missing_slots
        station_reports.append({
            "source_product_id": product,
            "station_location_id": station,
            "record_count_including_duplicates": len(values),
            "unique_timestamp_count": len(unique),
            "duplicate_timestamp_count": duplicates,
            "first_observed_at_utc": unique[0].isoformat() if unique else None,
            "last_observed_at_utc": unique[-1].isoformat() if unique else None,
            "interval_summary": {
                "interval_count_between_unique_instants": len(deltas),
                "expected_interval_hours_for_diagnostic_only": float(expected_interval_hours),
                "within_tolerance_interval_count": exact,
                "shorter_interval_count": short,
                "long_gap_count": len(long_gaps),
                "irregular_long_gap_count": irregular,
                "estimated_missing_slots_for_aligned_gaps_only": missing_slots,
                "tolerance_minutes": float(tolerance_minutes),
            },
            "long_gaps": long_gaps,
        })
    return {
        "report_version": "1.0",
        "input_record_count": len(records),
        "station_product_pair_count": len(station_reports),
        "expected_interval_hours_for_diagnostic_only": float(expected_interval_hours),
        "tolerance_minutes": float(tolerance_minutes),
        "totals": {
            "duplicate_timestamp_count": total_duplicates,
            "long_gap_count": total_long_gaps,
            "estimated_missing_slots_for_aligned_gaps_only": total_missing_slots,
        },
        "stations": station_reports,
        "data_imputed": False,
        "timestamps_synthesized": False,
        "completeness_approved": False,
        "interpretation": (
            "Interval diagnostics describe only gaps between observed timestamps. "
            "They do not establish the provider's exact transmission schedule, prove "
            "that an absent slot should contain a reading, or repair missing data."
        ),
    }
