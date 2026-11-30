import json
from pathlib import Path

from scripts.ingest_karnataka_groundwater import process_csv

FIXTURE = Path(__file__).parent / "fixtures" / "karnataka_groundwater_sample.csv"


def test_registered_product_metadata_is_written_into_each_normalized_record(tmp_path):
    product = {
        "product_id": "karnataka_department_telemetry_2021_2025",
        "resource_id": "b6e5ef9f-733b-41cd-bc6f-035807acb959",
        "resource_title": "Department telemetry 2021-2025",
        "publisher_label": "Karnataka GW",
        "cadence": "six_hourly_telemetry",
        "period": "2021-2025",
        "licence_status": "Other (Open)",
    }
    output = tmp_path / "records.jsonl"
    rejects = tmp_path / "rejects.jsonl"
    profile = process_csv(
        FIXTURE,
        output,
        rejects,
        source_url="https://example.test/resource.csv",
        source_dataset_url="https://example.test/dataset",
        source_product=product,
        limit=1,
    )
    record = json.loads(output.read_text(encoding="utf-8").splitlines()[0])
    metadata = record["metadata"]
    assert profile["row_counts"]["accepted_rows"] == 1
    assert metadata["source_product_id"] == product["product_id"]
    assert metadata["source_resource_id"] == product["resource_id"]
    assert metadata["source_cadence"] == "six_hourly_telemetry"
    assert metadata["source_period"] == "2021-2025"
    assert metadata["source_licence_status"] == "Other (Open)"
