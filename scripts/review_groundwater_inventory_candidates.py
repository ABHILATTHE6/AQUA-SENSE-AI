"""Review spatial groundwater inventory excerpts without building time-series joins."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.alignment.reference_inventory import review_reference_inventory_candidates


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON on line {number}: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {number} must be a JSON object")
        rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Screen spatial groundwater inventory candidates; no temporal join is performed"
    )
    parser.add_argument("--input", required=True, help="Inventory candidate JSONL")
    parser.add_argument("--study-area", default="belagavi_city_pilot")
    parser.add_argument("--study-areas-config", default="config/study_areas.json")
    parser.add_argument(
        "--output",
        default="reports/alignment/belagavi_groundwater_inventory_review.json",
    )
    parser.add_argument("--candidate-radius-km", type=float)
    args = parser.parse_args()

    try:
        config = json.loads(
            Path(args.study_areas_config).read_text(encoding="utf-8")
        )
        areas = config.get("study_areas", {})
        if args.study_area not in areas:
            raise ValueError(f"unknown study area: {args.study_area}")
        report = review_reference_inventory_candidates(
            read_jsonl(Path(args.input)),
            areas[args.study_area],
            candidate_radius_km=args.candidate_radius_km,
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"Reviewed {report['inventory_record_count']} inventory record(s); "
        f"{report['spatial_candidate_count']} within the city-reference discovery radius."
    )
    print("No exact daily timestamp was inferred; no weather join was created.")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
