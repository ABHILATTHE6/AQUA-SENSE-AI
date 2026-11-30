"""Download and profile a registered Karnataka groundwater resource."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.ingestion.groundwater_source_registry import (
    DEFAULT_REGISTRY_PATH,
    resolve_source_product,
)
from src.ingestion.karnataka_groundwater import (
    DEFAULT_SOURCE_TIMEZONE,
    SOURCE_DATASET_URL,
    SOURCE_DOWNLOAD_URL,
    normalize_groundwater_row,
    resolve_columns,
)
from src.quality.karnataka_groundwater import KarnatakaGroundwaterProfile
from src.validation.reference_target import validate_reference_target

USER_AGENT = "AQUA-SENSE-AI/0.1 (public-data ingestion; timeout and size guard enabled)"
DEFAULT_PRODUCT_ID = "karnataka_department_telemetry_2021_2025"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_csv(url: str, destination: Path, *, max_bytes: int) -> dict[str, Any]:
    """Stream a CSV to the raw layer with a byte cap and atomic finalization."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    written = 0
    content_type = ""
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content_type = (
                response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            )
            if content_type in {
                "text/html", "application/json", "application/xml", "text/xml"
            }:
                raise ValueError(
                    f"source returned {content_type}, not a CSV file; "
                    "check the resource URL or retry the portal later"
                )
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > max_bytes:
                raise ValueError(
                    f"source declares {content_length} bytes, above the configured "
                    f"{max_bytes}-byte cap"
                )
            with temporary.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        raise ValueError(f"download exceeded configured {max_bytes}-byte cap")
                    digest.update(chunk)
                    output.write(chunk)
        if written == 0:
            raise ValueError("source returned an empty file")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {
        "url": url,
        "content_type": content_type or None,
        "bytes": written,
        "sha256": digest.hexdigest(),
        "content_sha256_algorithm": "sha256",
    }


def _raw_row_for_json(row: dict[str, Any]) -> dict[str, Any]:
    return {str(key): value for key, value in row.items() if key is not None}


def process_csv(
    csv_path: Path,
    output_path: Path,
    rejects_path: Path,
    *,
    source_timezone: str = DEFAULT_SOURCE_TIMEZONE,
    source_url: str = SOURCE_DOWNLOAD_URL,
    source_dataset_url: str = SOURCE_DATASET_URL,
    source_product: dict[str, Any] | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    """Normalize valid rows, quarantine invalid rows, and return a quality report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rejects_path.parent.mkdir(parents=True, exist_ok=True)
    profile = KarnatakaGroundwaterProfile()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError("source CSV has no header row")
        columns = resolve_columns(reader.fieldnames)
        with output_path.open("w", encoding="utf-8", newline="\n") as output:
            with rejects_path.open("w", encoding="utf-8", newline="\n") as rejects:
                for row_number, raw_row in enumerate(reader, start=1):
                    if limit is not None and row_number > limit:
                        break
                    profile.begin_row()
                    clean_raw = _raw_row_for_json(raw_row)
                    try:
                        record = normalize_groundwater_row(
                            clean_raw,
                            row_number=row_number,
                            fieldnames=reader.fieldnames,
                            source_timezone=source_timezone,
                            source_url=source_url,
                            source_dataset_url=source_dataset_url,
                            source_product=source_product,
                            column_mapping=columns,
                        )
                        validate_reference_target(record)
                        profile.accept(record)
                        output.write(
                            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
                        )
                    except (TypeError, ValueError) as exc:
                        reason = str(exc)
                        profile.reject(reason)
                        rejects.write(json.dumps({
                            "source_row_number": row_number,
                            "reason": reason,
                            "raw_row": clean_raw,
                        }, ensure_ascii=False, sort_keys=True) + "\n")
    return profile.to_dict()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Acquire and normalize one exact registered groundwater resource"
    )
    parser.add_argument(
        "--product-id",
        default=DEFAULT_PRODUCT_ID,
        help="Exact product_id from config/groundwater_source_products.json",
    )
    parser.add_argument(
        "--source-registry",
        default=str(DEFAULT_REGISTRY_PATH),
        help="Resource-level source registry JSON",
    )
    parser.add_argument(
        "--acknowledge-no-license",
        action="store_true",
        help="Acknowledge review of a resource whose portal metadata says No License Provided",
    )
    parser.add_argument(
        "--input",
        help="Use an existing local provider CSV; skips network download",
    )
    parser.add_argument("--url", help="Override the registered resource download URL")
    parser.add_argument("--dataset-url", help="Override the registered dataset catalogue URL")
    parser.add_argument("--raw-output", help="Override the Git-ignored raw CSV destination")
    parser.add_argument("--output", help="Override normalized JSONL output destination")
    parser.add_argument("--rejects", help="Override rejected-row JSONL destination")
    parser.add_argument("--report", help="Override acquisition/quality report destination")
    parser.add_argument(
        "--source-timezone",
        help="Timezone assumed for source timestamps without an explicit offset",
    )
    parser.add_argument("--limit", type=int, help="Process only the first N data rows")
    parser.add_argument(
        "--max-download-mib",
        type=float,
        default=2048.0,
        help="Maximum download size in MiB; defaults to 2048 MiB",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Download even if the product-specific raw destination already exists",
    )
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.max_download_mib <= 0:
        parser.error("--max-download-mib must be positive")

    try:
        product = resolve_source_product(
            args.product_id,
            registry_path=args.source_registry,
            acknowledge_no_license=args.acknowledge_no_license,
        )
    except ValueError as exc:
        parser.error(str(exc))

    source_url = args.url or product["download_url"]
    dataset_url = args.dataset_url or product["dataset_url"]
    source_timezone = args.source_timezone or product.get(
        "source_timezone_assumption", DEFAULT_SOURCE_TIMEZONE
    )
    acquired_at = datetime.now(timezone.utc).isoformat()
    date_partition = datetime.now(timezone.utc).date().isoformat()

    default_output = Path("data/processed/reference") / f"{args.product_id}.jsonl"
    default_rejects = Path("data/processed/rejected") / f"{args.product_id}.jsonl"
    default_report = Path("reports/data_quality") / f"{args.product_id}.json"
    default_raw = (
        Path("data/raw/karnataka_groundwater")
        / args.product_id
        / date_partition
        / product.get("raw_filename", f"{args.product_id}.csv")
    )
    output_path = Path(args.output) if args.output else default_output
    rejects_path = Path(args.rejects) if args.rejects else default_rejects
    report_path = Path(args.report) if args.report else default_report

    if args.input:
        csv_path = Path(args.input)
        if not csv_path.is_file():
            parser.error(f"input CSV does not exist: {csv_path}")
        download_info = {
            "downloaded_in_this_run": False,
            "provided_local_path": str(csv_path),
            "bytes": csv_path.stat().st_size,
            "sha256": sha256_file(csv_path),
            "url": source_url,
        }
    else:
        raw_path = Path(args.raw_output) if args.raw_output else default_raw
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        if raw_path.exists() and not args.force_download:
            csv_path = raw_path
            download_info = {
                "downloaded_in_this_run": False,
                "reused_existing_raw_file": True,
                "bytes": csv_path.stat().st_size,
                "sha256": sha256_file(csv_path),
                "url": source_url,
            }
        else:
            csv_path = raw_path
            try:
                download_info = {
                    "downloaded_in_this_run": True,
                    **download_csv(
                        source_url,
                        csv_path,
                        max_bytes=int(args.max_download_mib * 1024 * 1024),
                    ),
                }
            except Exception as exc:
                parser.error(
                    f"download failed for {args.product_id}: {exc}. "
                    "Use --input with a locally downloaded CSV to process offline."
                )

    try:
        profile = process_csv(
            csv_path,
            output_path,
            rejects_path,
            source_timezone=source_timezone,
            source_url=source_url,
            source_dataset_url=dataset_url,
            source_product=product,
            limit=args.limit,
        )
    except (OSError, ValueError) as exc:
        parser.error(f"could not profile CSV: {exc}")

    report = {
        "report_version": "2.0",
        "source_id": product.get("source_id", "karnataka_groundwater"),
        "product_id": product["product_id"],
        "publisher_label": product["publisher_label"],
        "resource_id": product["resource_id"],
        "resource_title": product["resource_title"],
        "resource_page_url": product["resource_page_url"],
        "dataset_url": dataset_url,
        "download_url": source_url,
        "cadence": product["cadence"],
        "period": product["period"],
        "portal_data_last_updated": product.get("data_last_updated"),
        "licence_status": product["licence_status"],
        "acquired_at_utc": acquired_at,
        "source_timezone_assumption": source_timezone,
        "download": download_info,
        "raw_csv_path": str(csv_path),
        "normalized_jsonl_path": str(output_path),
        "rejected_rows_jsonl_path": str(rejects_path),
        "row_limit_applied": args.limit,
        "profile": profile,
        "ground_truth_status": "candidate_not_approved",
        "predictive_accuracy_assessed": False,
        "interpretation": (
            "This report describes one exact groundwater resource. Product ID, resource ID, "
            "publisher, cadence and period remain attached to every record. This acquisition "
            "does not validate the composite surface water-stress index."
        ),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    counts = profile["row_counts"]
    print(
        f"Resource {args.product_id}: read {counts['rows_read']} rows, "
        f"{counts['accepted_rows']} accepted, {counts['rejected_rows']} rejected."
    )
    print(f"Normalized data: {output_path}")
    print(f"Quality/provenance report: {report_path}")
    print("Records remain candidate hydrological context; no ground truth was approved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
