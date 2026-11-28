import csv
import json
from pathlib import Path

import pytest

from src.ingestion.karnataka_groundwater import (
    DEFAULT_SOURCE_TIMEZONE,
    normalize_groundwater_row,
    resolve_columns,
)
from src.quality.karnataka_groundwater import KarnatakaGroundwaterProfile
from src.validation.reference_target import validate_reference_target
from scripts.ingest_karnataka_groundwater import process_csv

FIXTURE = Path(__file__).parent / "fixtures" / "karnataka_groundwater_sample.csv"


def load_fixture_rows():
    with FIXTURE.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return reader.fieldnames, rows


def test_resolves_portal_header_and_normalizes_candidate_record():
    headers, rows = load_fixture_rows()
    record = normalize_groundwater_row(rows[0], row_number=1, fieldnames=headers)
    validate_reference_target(record)
    assert record["source"] == "karnataka_groundwater"
    assert record["target_variable"] == "groundwater_depth_m"
    assert record["value"] == 8.25
    assert record["unit"] == "m"
    assert record["observed_at"] == "2025-01-01T06:00:00+05:30"
    assert record["independence_assessment"]["status"] == "candidate"
    assert record["metadata"]["latitude"] == 12.3
    assert DEFAULT_SOURCE_TIMEZONE == "Asia/Kolkata"


def test_supports_kwris_six_hourly_preview_headers_and_dataset_provenance():
    headers = [
        "Station Code", "State", "District", "block_name", "GP Name",
        "Basin", "Sub Basin", "Latitude", "Longitude", "Monitoring Date",
        "Ground Water Level",
    ]
    row = {
        "Station Code": "KA-BGM-001",
        "State": "Karnataka",
        "District": "Belagavi",
        "block_name": "Belagavi",
        "GP Name": "Example GP",
        "Basin": "Krishna",
        "Sub Basin": "Ghataprabha",
        "Latitude": "15.86",
        "Longitude": "74.51",
        "Monitoring Date": "2025-01-01 06:00:00",
        "Ground Water Level": "8.25",
    }
    record = normalize_groundwater_row(
        row,
        row_number=1,
        fieldnames=headers,
        source_url="https://example.test/resource.csv",
        source_dataset_url="https://nwdp.nwic.gov.in/en/dataset/kwris-ground-water-telemetry-six-hourly-karnataka",
    )
    validate_reference_target(record)
    assert record["observed_at"] == "2025-01-01T06:00:00+05:30"
    assert record["location_id"].endswith("ka-bgm-001")
    assert record["metadata"]["station_code"] == "KA-BGM-001"
    assert record["metadata"]["gp_name"] == "Example GP"
    assert record["metadata"]["sub_basin"] == "Ghataprabha"
    assert record["metadata"]["dataset_url"].endswith(
        "kwris-ground-water-telemetry-six-hourly-karnataka"
    )
    assert record["metadata"]["source_product_id"] == (
        "kwris-ground-water-telemetry-six-hourly-karnataka"
    )


def test_station_code_is_stable_across_district_metadata_changes():
    headers = ["Station Code", "District", "Monitoring Date", "Ground Water Level"]
    first = normalize_groundwater_row(
        {
            "Station Code": "KA-001", "District": "Belagavi",
            "Monitoring Date": "2025-01-01 06:00:00", "Ground Water Level": "7.0",
        },
        row_number=1, fieldnames=headers,
    )
    second = normalize_groundwater_row(
        {
            "Station Code": "KA-001", "District": "Dharwad",
            "Monitoring Date": "2025-01-01 12:00:00", "Ground Water Level": "7.1",
        },
        row_number=2, fieldnames=headers,
    )
    assert first["location_id"] == second["location_id"]


def test_preserves_explicit_timestamp_offset():
    headers, rows = load_fixture_rows()
    rows[0]["Data Acquisition Time"] = "2025-01-01T00:30:00Z"
    record = normalize_groundwater_row(rows[0], row_number=1, fieldnames=headers)
    assert record["observed_at"] == "2025-01-01T00:30:00+00:00"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("Groundwater Level Telemetry 6 Hourly (meter)", "-1.0", "non-negative"),
        ("Groundwater Level Telemetry 6 Hourly (meter)", "not-a-number", "not numeric"),
        ("Data Acquisition Time", "", "missing observation timestamp"),
        ("Station", "", "missing station"),
    ],
)
def test_rejects_invalid_rows(field, value, message):
    headers, rows = load_fixture_rows()
    row = dict(rows[0])
    row[field] = value
    with pytest.raises(ValueError, match=message):
        normalize_groundwater_row(row, row_number=1, fieldnames=headers)


def test_rejects_unknown_required_header():
    with pytest.raises(ValueError, match="required CSV column not found"):
        resolve_columns(["Timestamp", "Station", "unrelated column"])


def test_profile_reports_coverage_and_reject_reasons():
    headers, rows = load_fixture_rows()
    profile = KarnatakaGroundwaterProfile()
    profile.begin_row()
    profile.accept(normalize_groundwater_row(rows[0], row_number=1, fieldnames=headers))
    profile.begin_row()
    profile.reject("invalid test row")
    report = profile.to_dict()
    assert report["row_counts"]["rows_read"] == 2
    assert report["row_counts"]["accepted_rows"] == 1
    assert report["row_counts"]["rejected_rows"] == 1
    assert report["coverage"]["unique_station_locations"] == 1
    assert report["measurement_range"]["min_groundwater_depth_m"] == 8.25


def test_cli_processing_writes_normalized_jsonl(tmp_path):
    output = tmp_path / "normalized" / "records.jsonl"
    rejects = tmp_path / "rejected" / "records.jsonl"
    profile = process_csv(FIXTURE, output, rejects, limit=2)
    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 2
    assert profile["row_counts"]["accepted_rows"] == 2
    assert profile["row_counts"]["rejected_rows"] == 0
    assert rejects.read_text(encoding="utf-8") == ""
