"""Review station metadata and coverage for a configured AQUA-SENSE study area."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.alignment.groundwater_station_review import review_groundwater_stations


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"invalid JSON on line {line_number}: {exc.msg}"
            ) from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_number} must contain a JSON object")
        rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Screen groundwater station metadata without approving stations or joining data"
    )
    parser.add_argument("--input", required=True, help="Normalized groundwater observations JSONL")
    parser.add_argument("--study-area", default="belagavi_city_pilot")
    parser.add_argument("--study-areas-config", default="config/study_areas.json")
    parser.add_argument(
        "--output",
        default="reports/alignment/belagavi_groundwater_station_review.json",
    )
    parser.add_argument("--candidate-radius-km", type=float)
    parser.add_argument("--timezone")
    args = parser.parse_args()

    try:
        config = json.loads(
            Path(args.study_areas_config).read_text(encoding="utf-8")
        )
        study_areas = config.get("study_areas", {})
        if args.study_area not in study_areas:
            raise ValueError(f"unknown study area: {args.study_area}")
        study_area = study_areas[args.study_area]
        records = read_jsonl(Path(args.input))
        report = review_groundwater_stations(
            records,
            study_area,
            candidate_radius_km=args.candidate_radius_km,
            timezone_name=args.timezone,
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    report["source_file"] = str(Path(args.input))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(
        f"Reviewed {report['input_summary']['record_count']} rows across "
        f"{report['input_summary']['station_count']} station IDs."
    )
    print(f"Screening statuses: {report['input_summary']['status_counts']}")
    print("No station was approved and no weather-groundwater join was performed.")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
