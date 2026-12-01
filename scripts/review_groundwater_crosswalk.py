"""Build a review-only crosswalk audit between inventory and telemetry reports."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.alignment.groundwater_crosswalk import audit_inventory_telemetry_crosswalk


def read_report(path: Path) -> dict[str, Any]:
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc.msg}") from exc
    if not isinstance(report, dict):
        raise ValueError(f"{path}: report must be a JSON object")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare inventory sites and telemetry stations; never approves a crosswalk"
    )
    parser.add_argument("--inventory-report", required=True, help="Output from the inventory review CLI")
    parser.add_argument("--telemetry-report", required=True, help="Output from the station review CLI")
    parser.add_argument("--output", default="reports/alignment/belagavi_inventory_telemetry_crosswalk.json")
    parser.add_argument("--co-location-km", type=float, default=0.25)
    parser.add_argument("--nearby-km", type=float, default=1.0)
    parser.add_argument("--local-proximity-km", type=float, default=5.0)
    parser.add_argument("--top-candidates", type=int, default=5)
    args = parser.parse_args()

    try:
        report = audit_inventory_telemetry_crosswalk(
            read_report(Path(args.inventory_report)),
            read_report(Path(args.telemetry_report)),
            co_location_km=args.co_location_km,
            nearby_km=args.nearby_km,
            local_proximity_km=args.local_proximity_km,
            top_candidates=args.top_candidates,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"Compared {report['inventory_record_count']} inventory site(s) against "
        f"{report['telemetry_station_count']} telemetry station(s)."
    )
    print("No station crosswalk was approved; no weather/time-series join was created.")
    print(f"Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
