"""Run one local groundwater CSV through validation, station review and crosswalk.

This command is intentionally offline: it never downloads or modifies the supplied
CSV. It keeps all normalized and review outputs under the Git-ignored processed layer.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scripts.ingest_karnataka_groundwater import process_csv, sha256_file
from src.alignment.groundwater_crosswalk import audit_inventory_telemetry_crosswalk
from src.alignment.groundwater_station_review import review_groundwater_stations
from src.alignment.reference_inventory import review_reference_inventory_candidates
from src.quality.telemetry_intervals import profile_telemetry_intervals
from src.ingestion.groundwater_source_registry import (
    DEFAULT_REGISTRY_PATH,
    resolve_source_product,
)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read JSONL objects and report malformed line numbers."""
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}: invalid JSON on line {line_number}: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}: line {line_number} must contain a JSON object")
        rows.append(row)
    return rows


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def run_local_intake(
    *,
    input_csv: Path,
    product: dict[str, Any],
    study_area: dict[str, Any],
    inventory_records: list[dict[str, Any]],
    output_dir: Path,
    source_timezone: str | None = None,
    row_limit: int | None = None,
) -> dict[str, Any]:
    """Normalize a supplied CSV and produce inventory, station and crosswalk reports."""
    if not input_csv.is_file():
        raise ValueError(f"input CSV does not exist: {input_csv}")
    if input_csv.stat().st_size <= 0:
        raise ValueError("input CSV is empty")
    if row_limit is not None and row_limit < 1:
        raise ValueError("row_limit must be at least 1")

    output_dir.mkdir(parents=True, exist_ok=True)
    normalized_path = output_dir / "normalized_observations.jsonl"
    rejected_path = output_dir / "rejected_rows.jsonl"

    timezone_name = source_timezone or product.get("source_timezone_assumption", "Asia/Kolkata")
    profile = process_csv(
        input_csv,
        normalized_path,
        rejected_path,
        source_timezone=timezone_name,
        source_url=product["download_url"],
        source_dataset_url=product["dataset_url"],
        source_product=product,
        limit=row_limit,
    )
    normalized_records = read_jsonl(normalized_path)

    interval_report = profile_telemetry_intervals(normalized_records)
    station_report = review_groundwater_stations(
        normalized_records,
        study_area,
        timezone_name=timezone_name,
    )
    station_report["source_file"] = str(normalized_path)
    inventory_report = review_reference_inventory_candidates(
        inventory_records,
        study_area,
    )
    crosswalk_report = audit_inventory_telemetry_crosswalk(
        inventory_report,
        station_report,
    )

    source_info = {
        "acquisition_method": "operator_supplied_local_csv",
        "pipeline_downloaded_source": False,
        "source_file": str(input_csv.resolve()),
        "source_bytes": input_csv.stat().st_size,
        "source_sha256": sha256_file(input_csv),
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "product_id": product["product_id"],
        "resource_id": product["resource_id"],
        "resource_title": product.get("resource_title"),
        "publisher_label": product["publisher_label"],
        "period": product["period"],
        "cadence": product["cadence"],
        "licence_status": product["licence_status"],
        "download_url": product["download_url"],
        "source_timezone_assumption": timezone_name,
        "row_limit_applied": row_limit,
    }
    acquisition_report = {
        "report_version": "1.0",
        "source": source_info,
        "profile": profile,
        "normalization": {
            "normalized_observation_count": len(normalized_records),
            "normalized_jsonl_path": str(normalized_path),
            "rejected_rows_jsonl_path": str(rejected_path),
        },
        "ground_truth_status": "candidate_not_approved",
        "predictive_accuracy_assessed": False,
    }

    crosswalk_reviews = crosswalk_report.get("inventory_crosswalk_reviews", [])
    run_summary = {
        "report_version": "1.0",
        "study_area_id": study_area["study_area_id"],
        "product_id": product["product_id"],
        "source_file_sha256": source_info["source_sha256"],
        "input_rows": profile["row_counts"]["rows_read"],
        "accepted_rows": profile["row_counts"]["accepted_rows"],
        "rejected_rows": profile["row_counts"]["rejected_rows"],
        "station_product_pairs": station_report["input_summary"]["station_product_pair_count"],
        "belagavi_station_status_counts": station_report["input_summary"]["status_counts"],
        "inventory_sites_reviewed": inventory_report["inventory_record_count"],
        "crosswalk_review_statuses": [
            row["telemetry_crosswalk_review_status"] for row in crosswalk_reviews
        ],
        "crosswalk_approved_count": crosswalk_report["crosswalk_approved_count"],
        "weather_join_created": False,
        "ground_truth_status": "candidate_not_approved",
        "interpretation": (
            "This is a local-file quality and candidate-screening run. A successful parse "
            "does not prove station identity, measurement-datum compatibility or target "
            "validity. No automatic crosswalk or weather join is performed."
        ),
    }

    write_json(output_dir / "interval_diagnostics.json", interval_report)
    write_json(output_dir / "acquisition_report.json", acquisition_report)
    write_json(output_dir / "station_review.json", station_report)
    write_json(output_dir / "inventory_review.json", inventory_report)
    write_json(output_dir / "crosswalk_review.json", crosswalk_report)
    write_json(output_dir / "run_summary.json", run_summary)

    return {
        "source": source_info,
        "profile": profile,
        "station_report": station_report,
        "interval_report": interval_report,
        "inventory_report": inventory_report,
        "crosswalk_report": crosswalk_report,
        "run_summary": run_summary,
        "output_dir": str(output_dir),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Process one locally downloaded groundwater CSV, inspect station coverage, "
            "and run the Belagavi inventory crosswalk. No network download is performed."
        )
    )
    parser.add_argument("--input", required=True, help="Path to the local source CSV")
    parser.add_argument(
        "--product-id",
        default="karnataka_department_telemetry_2021_2025",
        help="Exact registered product ID; choose 2026-2030 separately when needed",
    )
    parser.add_argument(
        "--source-registry",
        default=str(DEFAULT_REGISTRY_PATH),
        help="Resource-level source registry JSON",
    )
    parser.add_argument(
        "--acknowledge-no-license",
        action="store_true",
        help="Acknowledge the portal's missing licence metadata after a separate permission review",
    )
    parser.add_argument("--study-area", default="belagavi_city_pilot")
    parser.add_argument("--study-areas-config", default="config/study_areas.json")
    parser.add_argument(
        "--inventory-input",
        default="data/reference_candidates/cgwb_belagavi_jan_2023_inventory.jsonl",
    )
    parser.add_argument("--output-dir", help="Git-ignored output directory for normalized data and reports")
    parser.add_argument("--source-timezone", help="Override the registered source timezone assumption")
    parser.add_argument("--limit", type=int, help="Process only the first N CSV data rows")
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    try:
        product = resolve_source_product(
            args.product_id,
            registry_path=args.source_registry,
            acknowledge_no_license=args.acknowledge_no_license,
        )
        study_config = json.loads(
            Path(args.study_areas_config).read_text(encoding="utf-8")
        )
        study_areas = study_config.get("study_areas", {})
        if args.study_area not in study_areas:
            raise ValueError(f"unknown study area: {args.study_area}")
        inventory_records = read_jsonl(Path(args.inventory_input))
        default_output = (
            Path("data/processed/groundwater_intake") / args.product_id
        )
        output_dir = Path(args.output_dir) if args.output_dir else default_output
        result = run_local_intake(
            input_csv=Path(args.input),
            product=product,
            study_area=study_areas[args.study_area],
            inventory_records=inventory_records,
            output_dir=output_dir,
            source_timezone=args.source_timezone,
            row_limit=args.limit,
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    counts = result["profile"]["row_counts"]
    station_summary = result["station_report"]["input_summary"]
    print(
        f"Processed {counts['rows_read']} CSV row(s): "
        f"{counts['accepted_rows']} accepted, {counts['rejected_rows']} rejected."
    )
    print(
        f"Reviewed {station_summary['station_count']} station/product pair(s); "
        f"Belagavi screening: {station_summary['status_counts']}."
    )
    print(
        f"Reviewed {result['inventory_report']['inventory_record_count']} inventory site(s); "
        "no crosswalk was automatically approved."
    )
    print(
        f"Interval diagnostics: {result['interval_report']['totals']}"
    )
    print(f"SHA-256: {result['source']['source_sha256']}")
    print(f"Outputs: {result['output_dir']}")
    print("No weather join or model-target approval was created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
