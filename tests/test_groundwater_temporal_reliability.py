from datetime import datetime, timedelta, timezone
import pytest
from src.alignment.groundwater_temporal_reliability import profile_groundwater_temporal_reliability

def row(station, instant, product="department"):
    return {"location_id": station, "observed_at": instant, "target_variable": "groundwater_depth_m", "value": 8.0, "unit": "m", "metadata": {"source_product_id": product}}

def series(station, offsets, product="department"):
    origin = datetime(2025, 1, 1, 6, tzinfo=timezone.utc)
    return [row(station, (origin + timedelta(days=x)).isoformat(), product) for x in offsets]

def test_full_month_coverage_and_longest_run():
    station = profile_groundwater_temporal_reliability(series("well-a", list(range(31))))["stations"][0]
    assert station["observed_day_coverage_pct"] == 100.0
    assert station["longest_consecutive_observed_day_run"] == 31
    assert station["monthly_coverage"][0]["observed_day_coverage_pct"] == 100.0
    assert station["descriptive_reliability_band"] == "high_observed_day_coverage"

def test_missing_days_and_monthly_availability():
    station = profile_groundwater_temporal_reliability(series("well-a", [0, 1, 3, 5, 31, 32]))["stations"][0]
    assert station["calendar_span_days"] == 33
    assert station["missing_calendar_days_inside_span"] == 27
    assert station["longest_consecutive_observed_day_run"] == 2
    assert [x["month"] for x in station["monthly_coverage"]] == ["2025-01", "2025-02"]

def test_duplicate_rows_do_not_inflate_coverage():
    rows = series("well-a", list(range(14)))
    rows.append(rows[0].copy())
    station = profile_groundwater_temporal_reliability(rows)["stations"][0]
    assert station["record_count"] == 15
    assert station["unique_observed_day_count"] == 14
    assert station["duplicate_same_day_row_count"] == 1

def test_source_products_are_kept_separate():
    rows = series("same", list(range(14)), "department") + series("same", list(range(14)), "kwris")
    assert profile_groundwater_temporal_reliability(rows)["station_product_pair_count"] == 2

def test_short_history_is_not_ranked():
    station = profile_groundwater_temporal_reliability(series("well-a", [0, 1, 2]))["stations"][0]
    assert station["descriptive_reliability_band"] == "insufficient_history_for_screening"

@pytest.mark.parametrize("timestamp", [None, "bad", "2025-01-01T00:00:00"])
def test_invalid_timestamps_rejected(timestamp):
    with pytest.raises(ValueError):
        profile_groundwater_temporal_reliability([row("well-a", timestamp)])

def test_invalid_measurement_unit_rejected():
    bad = row("well-a", "2025-01-01T00:00:00+00:00")
    bad["unit"] = "ft"
    with pytest.raises(ValueError, match="metres"):
        profile_groundwater_temporal_reliability([bad])
