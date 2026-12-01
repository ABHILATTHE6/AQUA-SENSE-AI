import json

import pytest

from src.alignment.groundwater_crosswalk import audit_inventory_telemetry_crosswalk


INVENTORY = {
    "candidates": [{
        "record_id": "cgwb-belgaum1-2023",
        "source_product_id": "cgwb-january-2023",
        "site_name": "Belgaum1",
        "village": "Belgaum",
        "district": "Belagavi",
        "period_label": "2023-01",
        "observation_timestamp": None,
        "temporal_status": "period_label_only_no_exact_timestamp",
        "latitude": 15.8667,
        "longitude": 74.5000,
    }]
}


def station(
    station_id="department-104",
    *,
    name="Other well",
    village="Belgaum",
    district="Belgaum",
    latitude=15.8667,
    longitude=74.5000,
    dates=("2025-01-01", "2025-12-31"),
):
    return {
        "station_location_id": station_id,
        "source_product_id": "department-telemetry-2021-2025",
        "screening_status": "belagavi_city_radius_candidate_manual_review",
        "local_date_start": dates[0],
        "local_date_end": dates[1],
        "coordinate": {"latitude": latitude, "longitude": longitude},
        "metadata_values": {
            "station_name": [name],
            "village": [village],
            "district": [district],
        },
    }


def test_co_located_and_matching_inventory_name_is_candidate_not_approved():
    report = audit_inventory_telemetry_crosswalk(
        INVENTORY,
        {"stations": [station(name="Belgaum1")]},
    )
    review = report["inventory_crosswalk_reviews"][0]
    candidate = review["top_review_candidates"][0]
    assert review["telemetry_crosswalk_review_status"] == (
        "possible_identity_candidate_manual_verification_required"
    )
    assert candidate["exact_station_name_or_code_match"] is True
    assert candidate["same_village_or_gp_name"] is True
    assert candidate["same_district"] is True
    assert candidate["distance_km"] == pytest.approx(0.0, abs=0.001)
    assert review["crosswalk_approved"] is False
    assert report["automatic_crosswalk_performed"] is False
    assert report["weather_join_created"] is False


def test_nearby_station_is_spatial_context_not_identity():
    report = audit_inventory_telemetry_crosswalk(
        INVENTORY,
        {"stations": [station(latitude=15.88, longitude=74.51)]},
    )
    review = report["inventory_crosswalk_reviews"][0]
    assert review["telemetry_crosswalk_review_status"] == (
        "spatial_candidates_found_identity_unverified"
    )
    assert review["exact_station_name_or_code_match_count"] == 0
    assert review["stations_within_local_proximity_threshold"] == 1
    assert review["crosswalk_approved"] is False


def test_no_station_report_is_explicitly_not_a_match():
    report = audit_inventory_telemetry_crosswalk(INVENTORY, {"stations": []})
    assert report["inventory_crosswalk_reviews"][0]["telemetry_crosswalk_review_status"] == (
        "no_telemetry_station_inventory_available"
    )
    assert report["telemetry_station_count"] == 0


def test_district_disagreement_does_not_create_identity_match():
    report = audit_inventory_telemetry_crosswalk(
        INVENTORY,
        {"stations": [station(district="Dharwad")]},
    )
    candidate = report["inventory_crosswalk_reviews"][0]["top_review_candidates"][0]
    assert candidate["same_district"] is False
    assert report["inventory_crosswalk_reviews"][0]["crosswalk_approved"] is False


def test_missing_station_coordinates_preserve_metadata_identity_evidence():
    report = audit_inventory_telemetry_crosswalk(
        INVENTORY,
        {"stations": [station(name="Belgaum1", latitude=None, longitude=None)]},
    )
    candidate = report["inventory_crosswalk_reviews"][0]["top_review_candidates"][0]
    assert candidate["distance_km"] is None
    assert candidate["exact_station_name_or_code_match"] is True
    assert candidate["proximity_band"] == "distance_unavailable"


def test_thresholds_must_be_ordered_and_finite():
    with pytest.raises(ValueError, match="satisfy"):
        audit_inventory_telemetry_crosswalk(
            INVENTORY, {"stations": []},
            co_location_km=1.0, nearby_km=0.5, local_proximity_km=5.0,
        )
    with pytest.raises(ValueError, match="positive finite"):
        audit_inventory_telemetry_crosswalk(
            INVENTORY, {"stations": []}, local_proximity_km=float("inf")
        )


def test_cli_writes_crosswalk_review_report(tmp_path, monkeypatch, capsys):
    import sys
    from scripts.review_groundwater_crosswalk import main

    inventory_path = tmp_path / "inventory.json"
    telemetry_path = tmp_path / "telemetry.json"
    output_path = tmp_path / "crosswalk.json"
    inventory_path.write_text(json.dumps(INVENTORY), encoding="utf-8")
    telemetry_path.write_text(json.dumps({"stations": [station()]}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "review_groundwater_crosswalk.py",
        "--inventory-report", str(inventory_path),
        "--telemetry-report", str(telemetry_path),
        "--output", str(output_path),
    ])
    assert main() == 0
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["inventory_record_count"] == 1
    assert result["telemetry_station_count"] == 1
    assert "No station crosswalk was approved" in capsys.readouterr().out
