import json
from pathlib import Path

import pytest

from src.alignment.reference_inventory import review_reference_inventory_candidates


AREA = {
    "study_area_id": "belagavi_city_pilot",
    "name": "Belagavi City Pilot",
    "latitude": 15.8521,
    "longitude": 74.5045,
    "timezone": "Asia/Kolkata",
    "groundwater_station_candidate_radius_km": 15.0,
}


def test_cgwb_belgaum1_is_spatial_candidate_but_not_daily_join_eligible():
    path = (
        Path(__file__).parents[1]
        / "data"
        / "reference_candidates"
        / "cgwb_belagavi_jan_2023_inventory.jsonl"
    )
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = review_reference_inventory_candidates(records, AREA)
    candidate = report["candidates"][0]
    assert candidate["site_name"] == "Belgaum1"
    assert candidate["distance_from_study_area_km"] == pytest.approx(1.6933, abs=0.001)
    assert candidate["spatial_screening_status"] == "belagavi_city_radius_spatial_candidate"
    assert candidate["temporal_status"] == "period_label_only_no_exact_timestamp"
    assert candidate["eligible_for_daily_weather_join"] is False
    assert report["daily_join_created"] is False


def test_inventory_candidate_outside_district_or_radius_is_not_accepted():
    row = {
        "record_id": "outside",
        "source": "cgwb_groundwater",
        "period_label": "2023-01",
        "district": "Dharwad",
        "latitude": 15.8667,
        "longitude": 74.5000,
        "water_level_m_bgl": 7.09,
    }
    report = review_reference_inventory_candidates([row], AREA)
    assert report["candidates"][0]["spatial_screening_status"] == "outside_belagavi_district"


def test_inventory_rows_require_valid_coordinate_and_measurement_values():
    invalid = {
        "record_id": "invalid",
        "district": "Belagavi",
        "latitude": float("nan"),
        "longitude": 74.5,
        "water_level_m_bgl": 7.0,
    }
    with pytest.raises(ValueError, match="invalid coordinates"):
        review_reference_inventory_candidates([invalid], AREA)
    invalid["latitude"] = 15.8
    invalid["water_level_m_bgl"] = float("inf")
    with pytest.raises(ValueError, match="invalid water_level"):
        review_reference_inventory_candidates([invalid], AREA)
