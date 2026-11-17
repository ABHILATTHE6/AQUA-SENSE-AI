"""Audit temporal coverage between Belagavi daily weather and groundwater summaries."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.alignment.temporal_coverage import build_temporal_coverage_report


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON on line {line_number}: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_number} must contain a JSON object")
        rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare daily weather and groundwater date coverage without joining values"
    )
    parser.add_argument("--weather-daily", required=True, help="Complete daily weather JSONL")
    parser.add_argument(
        "--groundwater-daily",
        required=True,
        help="Daily groundwater summaries from prepare_groundwater_alignment.py",
    )
    parser.add_argument("--study-area", default="belagavi_city_pilot")
    parser.add_argument("--study-areas-config", default="config/study_areas.json")
    parser.add_argument(
        "--output",
        default="reports/alignment/belagavi_temporal_coverage.json",
    )
    args = parser.parse_args()

    try:
        config = json.loads(Path(args.study_areas_config).read_text(encoding="utf-8"))
        study_areas = config.get("study_areas", {})
        if args.study_area not in study_areas:
            raise ValueError(f"unknown study area: {args.study_area}")
        study_area = study_areas[args.study_area]
        weather_rows = read_jsonl(Path(args.weather_daily))
        groundwater_rows = read_jsonl(Path(args.groundwater_daily))
        report = build_temporal_coverage_report(
            weather_rows,
            groundwater_rows,
            weather_location_id=study_area["location_id"],
            timezone_name=study_area["timezone"],
        )
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    report["study_area_id"] = study_area["study_area_id"]
    report["study_area_name"] = study_area["name"]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(
        f"Weather days: {report['weather_coverage']['observed_day_count']}; "
        f"groundwater stations: {report['groundwater_station_count']}."
    )
    print("Coverage audit only: no weather-groundwater join was performed.")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
