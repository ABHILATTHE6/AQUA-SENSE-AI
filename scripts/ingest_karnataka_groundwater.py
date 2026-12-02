"""Download and profile a registered Karnataka groundwater resource."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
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


def download_csv(
    url: str,
    destination: Path,
    *,
    max_bytes: int,
    resume: bool = True,
) -> dict[str, Any]:
    """Stream a CSV with atomic finalization and validator-safe HTTP range resume.

    A partial file is resumed only when its sidecar belongs to the same URL and
    carries an ETag or Last-Modified validator. If the server ignores Range,
    the response is safely written from byte zero.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    state_path = temporary.with_name(temporary.name + ".json")

    def discard_partial() -> None:
        temporary.unlink(missing_ok=True)
        state_path.unlink(missing_ok=True)

    offset = 0
    previous_state: dict[str, Any] = {}
    if resume and temporary.is_file() and state_path.is_file():
        try:
            previous_state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous_state = {}
        same_url = previous_state.get("url") == url
        has_validator = bool(previous_state.get("etag") or previous_state.get("last_modified"))
        if same_url and has_validator:
            offset = temporary.stat().st_size
        else:
            discard_partial()
            previous_state = {}
    elif temporary.exists() or state_path.exists():
        discard_partial()

    request_headers = {"User-Agent": USER_AGENT}
    if offset:
        request_headers["Range"] = f"bytes={offset}-"
        request_headers["If-Range"] = (
            previous_state.get("etag") or previous_state.get("last_modified")
        )

    request = urllib.request.Request(url, headers=request_headers)
    content_type = ""
    response_bytes = 0
    expected_total: int | None = None
    resumed_from = 0
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status = getattr(response, "status", None)
            if status is None:
                getcode = getattr(response, "getcode", None)
                status = getcode() if callable(getcode) else 200
            status = int(status or 200)
            content_type = (
                response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            )
            if content_type in {
                "text/html", "application/json", "application/xml", "text/xml"
            }:
                discard_partial()
                raise ValueError(
                    f"source returned {content_type}, not a CSV file; "
                    "check the resource URL or retry the portal later"
                )

            append_mode = False
            if offset and status == 206:
                content_range = response.headers.get("Content-Range", "")
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+|\*)", content_range.strip())
                if not match or int(match.group(1)) != offset:
                    discard_partial()
                    raise ValueError("server returned an invalid Content-Range for resume")
                response_etag = response.headers.get("ETag")
                response_modified = response.headers.get("Last-Modified")
                if (
                    previous_state.get("etag") and response_etag
                    and previous_state["etag"] != response_etag
                ) or (
                    previous_state.get("last_modified") and response_modified
                    and previous_state["last_modified"] != response_modified
                ):
                    discard_partial()
                    raise ValueError("source validator changed during resumed download")
                append_mode = True
                resumed_from = offset
                total_text = match.group(3)
                if total_text != "*":
                    expected_total = int(total_text)
                    if expected_total > max_bytes:
                        discard_partial()
                        raise ValueError(
                            f"source declares {expected_total} bytes, above the configured "
                            f"{max_bytes}-byte cap"
                        )
            elif status == 200:
                # The server ignored Range or the file changed: restart from byte zero.
                offset = 0
                resumed_from = 0
            else:
                discard_partial()
                raise ValueError(f"unexpected HTTP status {status} while downloading CSV")

            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    declared_length = int(content_length)
                except ValueError as exc:
                    discard_partial()
                    raise ValueError("source returned an invalid Content-Length") from exc
                if declared_length < 0 or offset + declared_length > max_bytes:
                    discard_partial()
                    raise ValueError(
                        f"source exceeds the configured {max_bytes}-byte download cap"
                    )
                if expected_total is None:
                    expected_total = offset + declared_length

            if append_mode and expected_total is None and not content_length:
                # Range responses should declare their complete length in Content-Range.
                discard_partial()
                raise ValueError("resumed response did not declare a complete Content-Range size")

            state = {
                "url": url,
                "etag": response.headers.get("ETag") or previous_state.get("etag"),
                "last_modified": (
                    response.headers.get("Last-Modified")
                    or previous_state.get("last_modified")
                ),
            }
            state_path.write_text(
                json.dumps(state, sort_keys=True) + "\n", encoding="utf-8"
            )
            mode = "ab" if append_mode else "wb"
            with temporary.open(mode) as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    response_bytes += len(chunk)
                    current_size = offset + response_bytes
                    if current_size > max_bytes:
                        discard_partial()
                        raise ValueError(
                            f"download exceeded configured {max_bytes}-byte cap"
                        )
                    output.write(chunk)

        final_size = temporary.stat().st_size if temporary.exists() else 0
        if expected_total is not None and final_size != expected_total:
            if final_size > expected_total:
                discard_partial()
                raise ValueError("download is larger than the server-declared resource size")
            raise OSError(
                f"download interrupted at {final_size} of {expected_total} bytes; "
                "partial file retained for a validator-checked resume"
            )
        if final_size == 0:
            discard_partial()
            raise ValueError("source returned an empty file")

        checksum = sha256_file(temporary)
        temporary.replace(destination)
        state_path.unlink(missing_ok=True)
        return {
            "url": url,
            "content_type": content_type or None,
            "bytes": final_size,
            "sha256": checksum,
            "content_sha256_algorithm": "sha256",
            "resumed": bool(resumed_from),
            "resumed_from_bytes": resumed_from,
            "etag": state.get("etag"),
            "last_modified": state.get("last_modified"),
        }
    except Exception:
        # Keep only a validator-backed partial file after an interrupted transfer.
        can_resume_later = False
        if temporary.is_file() and temporary.stat().st_size > 0 and state_path.is_file():
            try:
                state_check = json.loads(state_path.read_text(encoding="utf-8"))
                can_resume_later = (
                    state_check.get("url") == url
                    and bool(state_check.get("etag") or state_check.get("last_modified"))
                )
            except (OSError, json.JSONDecodeError):
                can_resume_later = False
        if not can_resume_later:
            discard_partial()
        raise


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
    parser.add_argument(
        "--no-resume-download",
        action="store_true",
        help="Discard any validator-backed partial file and start a fresh download",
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
                        resume=not args.no_resume_download,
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
