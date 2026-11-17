import pytest

from src.alignment.temporal_coverage import build_temporal_coverage_report


def weather_day(day, *, location="belagavi_city_pilot", timezone="Asia/Kolkata", complete=True):
    return {
        "date": day,
        "location_id": location,
        "calendar_timezone": timezone,
        "complete_hourly_day": complete,
    }


def groundwater_day(
    station,
    day,
    *,
    timezone="Asia/Kolkata",
    status="sufficient_observations",
):
    return {
        "location_id": station,
        "date": day,
        "timezone": timezone,
        "daily_summary_status": status,
    }


def test_full_temporal_overlap_is_reported_without_joining_values():
    report = build_temporal_coverage_report(
        [weather_day("2025-01-01"), weather_day("2025-01-02")],
        [
            groundwater_day("well-a", "2025-01-01"),
            groundwater_day("well-a", "2025-01-02", status="insufficient_observations"),
        ],
        weather_location_id="belagavi_city_pilot",
    )
    station = report["stations"][0]
    assert station["temporal_status"] == "full_station_date_overlap"
    assert station["groundwater_days_with_weather"] == 2
    assert station["sufficient_groundwater_days_with_weather"] == 1
    assert station["groundwater_days_with_weather_pct"] == 100.0
    assert report["automatic_join_performed"] is False


def test_partial_overlap_and_missing_weather_days_are_visible():
    report = build_temporal_coverage_report(
        [weather_day("2025-01-01"), weather_day("2025-01-03")],
        [
            groundwater_day("well-a", "2025-01-01"),
            groundwater_day("well-a", "2025-01-02"),
            groundwater_day("well-a", "2025-01-03"),
        ],
        weather_location_id="belagavi_city_pilot",
    )
    station = report["stations"][0]
    assert report["weather_coverage"]["missing_days_inside_span"] == 1
    assert station["temporal_status"] == "partial_temporal_overlap"
    assert station["groundwater_days_with_weather"] == 2
    assert station["groundwater_days_with_weather_pct"] == 66.67
    assert station["groundwater_span_weather_calendar_coverage_pct"] == 66.67


def test_no_overlap_is_reported():
    report = build_temporal_coverage_report(
        [weather_day("2025-01-01")],
        [groundwater_day("well-a", "2024-12-31")],
        weather_location_id="belagavi_city_pilot",
    )
    assert report["stations"][0]["temporal_status"] == "no_temporal_overlap"
    assert report["stations"][0]["groundwater_days_with_weather"] == 0


def test_timezone_mismatch_is_rejected():
    with pytest.raises(ValueError, match="timezone does not match"):
        build_temporal_coverage_report(
            [weather_day("2025-01-01", timezone="UTC")],
            [],
            weather_location_id="belagavi_city_pilot",
        )
    with pytest.raises(ValueError, match="timezone does not match"):
        build_temporal_coverage_report(
            [],
            [groundwater_day("well-a", "2025-01-01", timezone="UTC")],
            weather_location_id="belagavi_city_pilot",
        )


def test_duplicate_station_day_and_incomplete_weather_are_rejected():
    with pytest.raises(ValueError, match="duplicate groundwater day"):
        build_temporal_coverage_report(
            [weather_day("2025-01-01")],
            [
                groundwater_day("well-a", "2025-01-01"),
                groundwater_day("well-a", "2025-01-01"),
            ],
            weather_location_id="belagavi_city_pilot",
        )
    with pytest.raises(ValueError, match="complete hourly day"):
        build_temporal_coverage_report(
            [weather_day("2025-01-01", complete=False)],
            [],
            weather_location_id="belagavi_city_pilot",
        )


def test_unselected_weather_locations_are_not_mixed_into_report():
    report = build_temporal_coverage_report(
        [
            weather_day("2025-01-01", location="demo_location"),
            weather_day("2025-01-02", location="belagavi_city_pilot"),
        ],
        [groundwater_day("well-a", "2025-01-01")],
        weather_location_id="belagavi_city_pilot",
    )
    assert report["weather_coverage"]["observed_day_count"] == 1
    assert report["stations"][0]["temporal_status"] == "no_temporal_overlap"
