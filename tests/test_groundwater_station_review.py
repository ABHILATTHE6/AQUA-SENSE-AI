import pytest

from src.alignment.groundwater_station_review import review_groundwater_stations


AREA = {
    "study_area_id": "belagavi_city_pilot",
    "name": "Belagavi City Pilot",
    "latitude": 15.8521,
    "longitude": 74.5045,
    "timezone": "Asia/Kolkata",
    "groundwater_station_candidate_radius_km": 15,
    "coordinate_semantics": "Representative city reference point.",
}


def record(
    timestamp,
    *,
    station="kgw-karnataka-belagavi-well-a",
    district="Belagavi",
    latitude=15.86,
    longitude=74.51,
    depth=8.1,
    basin="Krishna",
    elevation=720.0,
):
    return {
        "reference_id": f"ref-{station}-{timestamp}",
        "observed_at": timestamp,
        "location_id": station,
        "source": "karnataka_groundwater",
        "target_variable": "groundwater_depth_m",
        "value": depth,
        "unit": "m",
        "metadata": {
            "station_name": "Well A",
            "district": district,
            "block": "Belagavi",
            "basin": basin,
            "latitude": latitude,
            "longitude": longitude,
            "elevation_msl_m": elevation,
        },
    }


def test_nearby_belagavi_station_is_candidate_not_approved():
    report = review_groundwater_stations(
        [
            record("2025-01-01T06:00:00+05:30"),
            record("2025-01-01T12:00:00+05:30"),
            record("2025-01-03T06:00:00+05:30"),
        ],
        AREA,
    )
    station = report["stations"][0]
    assert station["screening_status"] == "belagavi_city_radius_candidate_manual_review"
    assert station["record_count"] == 3
    assert station["unique_local_day_count"] == 2
    assert station["calendar_span_days"] == 3
    assert station["observed_day_coverage_pct"] == pytest.approx(66.67)
    assert station["observations_per_observed_day"]["minimum"] == 1
    assert station["observations_per_observed_day"]["maximum"] == 2
    assert station["automatic_approval"] is False
    assert report["automatic_join_performed"] is False


def test_belagavi_district_station_outside_city_radius_is_not_mislabelled_nearby():
    report = review_groundwater_stations(
        [record("2025-01-01T06:00:00+05:30", latitude=16.2, longitude=74.8)],
        AREA,
    )
    assert report["stations"][0]["screening_status"] == "belagavi_district_outside_city_radius"
    assert report["stations"][0]["coordinate"]["within_city_reference_radius"] is False


def test_belagavi_and_legacy_belgaum_names_are_supported():
    report = review_groundwater_stations(
        [record("2025-01-01T06:00:00+05:30", district="Belgaum")],
        AREA,
    )
    assert report["stations"][0]["screening_status"] == "belagavi_city_radius_candidate_manual_review"


def test_belagavi_and_belgaum_aliases_across_rows_are_not_a_conflict():
    report = review_groundwater_stations(
        [
            record("2025-01-01T06:00:00+05:30", district="Belagavi"),
            record("2025-01-01T12:00:00+05:30", district="Belgaum"),
        ],
        AREA,
    )
    assert report["stations"][0]["screening_status"] == "belagavi_city_radius_candidate_manual_review"


def test_other_district_is_outside_belagavi_pilot():
    report = review_groundwater_stations(
        [record("2025-01-01T06:00:00+05:30", district="Dharwad")],
        AREA,
    )
    assert report["stations"][0]["screening_status"] == "outside_belagavi_district"


def test_missing_coordinates_and_district_are_explicit():
    report = review_groundwater_stations(
        [record("2025-01-01T06:00:00+05:30", district=None, latitude=None, longitude=None)],
        AREA,
    )
    station = report["stations"][0]
    assert station["screening_status"] == "district_metadata_missing"
    assert station["coordinate"]["latitude"] is None
    assert station["coordinate"]["rows_missing_or_invalid_coordinates"] == 1


def test_conflicting_coordinates_or_district_metadata_require_review():
    rows = [
        record("2025-01-01T06:00:00+05:30"),
        record("2025-01-01T12:00:00+05:30", latitude=15.9, longitude=74.6),
    ]
    report = review_groundwater_stations(rows, AREA)
    assert report["stations"][0]["screening_status"] == "metadata_conflict_review_required"

    district_rows = [
        record("2025-01-01T06:00:00+05:30", district="Belagavi"),
        record("2025-01-01T12:00:00+05:30", district="Dharwad"),
    ]
    district_report = review_groundwater_stations(district_rows, AREA)
    assert district_report["stations"][0]["screening_status"] == "metadata_conflict_review_required"


def test_same_station_id_from_different_source_products_is_not_combined():
    first = record("2025-01-01T06:00:00+05:30")
    second = record("2025-01-02T06:00:00+05:30")
    first["metadata"]["source_product_id"] = "department-telemetry"
    first["metadata"]["dataset_url"] = "https://example.test/department"
    second["metadata"]["source_product_id"] = "kwris-telemetry"
    second["metadata"]["dataset_url"] = "https://example.test/kwris"
    report = review_groundwater_stations([first, second], AREA)
    assert report["input_summary"]["station_product_pair_count"] == 2
    assert {row["source_product_id"] for row in report["stations"]} == {
        "department-telemetry", "kwris-telemetry"
    }


def test_duplicate_instants_with_different_offsets_are_counted():
    first = record("2025-01-01T00:00:00+00:00")
    second = record("2025-01-01T05:30:00+05:30")
    report = review_groundwater_stations([first, second], AREA)
    assert report["stations"][0]["duplicate_timestamp_count"] == 1


def test_timezone_naive_timestamps_and_invalid_depths_are_rejected():
    with pytest.raises(ValueError, match="timezone-naive"):
        review_groundwater_stations([record("2025-01-01T06:00:00")], AREA)
    with pytest.raises(ValueError, match="invalid depth"):
        review_groundwater_stations(
            [record("2025-01-01T06:00:00+05:30", depth=float("nan"))],
            AREA,
        )


def test_invalid_units_and_coordinates_are_rejected_or_flagged():
    bad_unit = record("2025-01-01T06:00:00+05:30")
    bad_unit["unit"] = "ft"
    with pytest.raises(ValueError, match="must use metres"):
        review_groundwater_stations([bad_unit], AREA)
    bad_coord = record("2025-01-01T06:00:00+05:30", latitude=float("nan"))
    report = review_groundwater_stations([bad_coord], AREA)
    assert report["stations"][0]["screening_status"] == "coordinates_missing_or_invalid"


def test_cli_writes_station_review_report(tmp_path, monkeypatch, capsys):
    import json
    import sys

    from scripts.review_groundwater_stations import main

    input_path = tmp_path / "groundwater.jsonl"
    output_path = tmp_path / "review.json"
    sample = record("2025-01-01T06:00:00+05:30")
    input_path.write_text(json.dumps(sample) + "\n", encoding="utf-8")

    config_path = tmp_path / "study_areas.json"
    config_path.write_text(
        json.dumps({"study_areas": {"belagavi_city_pilot": AREA}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", [
        "review_groundwater_stations.py",
        "--input", str(input_path),
        "--study-areas-config", str(config_path),
        "--output", str(output_path),
    ])
    assert main() == 0
    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert report["input_summary"]["station_count"] == 1
    assert report["ground_truth_status"] == "candidate_not_approved"
    assert "No station was approved" in capsys.readouterr().out
