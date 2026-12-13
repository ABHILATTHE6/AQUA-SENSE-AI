import json
import sys
from pathlib import Path

from scripts.run_belagavi_groundwater_intake import main, run_local_intake
from src.ingestion.groundwater_source_registry import resolve_source_product


ROOT = Path(__file__).parents[1]
SAMPLE_CSV = ROOT / "tests" / "fixtures" / "karnataka_groundwater_sample.csv"
INVENTORY = ROOT / "data" / "reference_candidates" / "cgwb_belagavi_jan_2023_inventory.jsonl"
AREA = {
    "study_area_id": "belagavi_city_pilot",
    "name": "Belagavi City Pilot",
    "latitude": 15.8521,
    "longitude": 74.5045,
    "timezone": "Asia/Kolkata",
    "groundwater_station_candidate_radius_km": 15.0,
    "coordinate_semantics": "Representative city reference point.",
}


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_local_intake_runs_all_review_stages_without_network(tmp_path):
    result = run_local_intake(
        input_csv=SAMPLE_CSV,
        product=resolve_source_product("karnataka_department_telemetry_2021_2025"),
        study_area=AREA,
        inventory_records=load_jsonl(INVENTORY),
        output_dir=tmp_path / "processed",
    )

    assert result["profile"]["row_counts"]["rows_read"] == 3
    assert result["profile"]["row_counts"]["accepted_rows"] == 3
    assert result["profile"]["row_counts"]["rejected_rows"] == 0
    assert result["station_report"]["input_summary"]["station_count"] == 2
    assert result["inventory_report"]["inventory_record_count"] == 1
    assert result["crosswalk_report"]["automatic_crosswalk_performed"] is False
    assert result["crosswalk_report"]["weather_join_created"] is False
    assert result["run_summary"]["ground_truth_status"] == "candidate_not_approved"
    assert result["source"]["pipeline_downloaded_source"] is False
    for name in (
        "normalized_observations.jsonl",
        "interval_diagnostics.json",
        "rejected_rows.jsonl",
        "acquisition_report.json",
        "station_review.json",
        "inventory_review.json",
        "crosswalk_review.json",
        "run_summary.json",
    ):
        assert (tmp_path / "processed" / name).is_file()


def test_local_intake_cli_writes_auditable_report_bundle(tmp_path, monkeypatch, capsys):
    output_dir = tmp_path / "aqua-output"
    monkeypatch.setattr(sys, "argv", [
        "run_belagavi_groundwater_intake.py",
        "--input", str(SAMPLE_CSV),
        "--output-dir", str(output_dir),
    ])

    assert main() == 0
    summary = json.loads((output_dir / "run_summary.json").read_text(encoding="utf-8"))
    assert summary["input_rows"] == 3
    assert summary["station_product_pairs"] == 2
    assert summary["weather_join_created"] is False
    assert "No weather join" in capsys.readouterr().out


def test_local_intake_rejects_empty_csv(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    try:
        run_local_intake(
            input_csv=empty,
            product=resolve_source_product("karnataka_department_telemetry_2021_2025"),
            study_area=AREA,
            inventory_records=[],
            output_dir=tmp_path / "output",
        )
    except ValueError as exc:
        assert "empty" in str(exc)
    else:
        raise AssertionError("empty CSV should be rejected")
