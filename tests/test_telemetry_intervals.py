import pytest

from src.quality.telemetry_intervals import profile_telemetry_intervals


def row(station, timestamp, product="department-2021-2025"):
    return {
        "location_id": station,
        "observed_at": timestamp,
        "target_variable": "groundwater_depth_m",
        "value": 8.0,
        "unit": "m",
        "metadata": {"source_product_id": product},
    }


def test_reports_expected_intervals_duplicates_and_aligned_gaps():
    report = profile_telemetry_intervals([
        row("well-a", "2025-01-01T00:00:00+00:00"),
        row("well-a", "2025-01-01T06:00:00+00:00"),
        row("well-a", "2025-01-01T18:00:00+00:00"),
        row("well-a", "2025-01-01T18:00:00+00:00"),
    ])
    station = report["stations"][0]
    assert station["record_count_including_duplicates"] == 4
    assert station["unique_timestamp_count"] == 3
    assert station["duplicate_timestamp_count"] == 1
    assert station["interval_summary"]["within_tolerance_interval_count"] == 1
    assert station["interval_summary"]["long_gap_count"] == 1
    assert station["interval_summary"]["estimated_missing_slots_for_aligned_gaps_only"] == 1
    assert report["data_imputed"] is False


def test_irregular_long_gap_is_not_converted_to_missing_six_hour_slots():
    report = profile_telemetry_intervals([
        row("well-a", "2025-01-01T00:00:00+00:00"),
        row("well-a", "2025-01-01T10:00:00+00:00"),
    ])
    gap = report["stations"][0]["long_gaps"][0]
    assert gap["alignment_status"] == "irregular_gap_not_counted_as_slots"
    assert gap["missing_six_hour_slots_if_aligned"] is None
    assert report["totals"]["estimated_missing_slots_for_aligned_gaps_only"] == 0


def test_source_products_are_profiled_separately():
    report = profile_telemetry_intervals([
        row("same-id", "2025-01-01T00:00:00+00:00", "department"),
        row("same-id", "2025-01-02T00:00:00+00:00", "kwris"),
    ])
    assert report["station_product_pair_count"] == 2


@pytest.mark.parametrize("timestamp", ["2025-01-01T00:00:00", None, "bad"])
def test_invalid_timestamps_are_rejected(timestamp):
    with pytest.raises(ValueError):
        profile_telemetry_intervals([row("well-a", timestamp)])


def test_invalid_expected_interval_and_measurement_contract_are_rejected():
    with pytest.raises(ValueError, match="positive and finite"):
        profile_telemetry_intervals([], expected_interval_hours=0)
    bad = row("well-a", "2025-01-01T00:00:00+00:00")
    bad["unit"] = "ft"
    with pytest.raises(ValueError, match="metres"):
        profile_telemetry_intervals([bad])


def test_reports_interval_distribution_and_cadence_assessment():
    report = profile_telemetry_intervals([
        row("well-a", "2025-01-01T00:00:00+00:00"),
        row("well-a", "2025-01-01T06:00:00+00:00"),
        row("well-a", "2025-01-01T12:00:00+00:00"),
        row("well-a", "2025-01-01T18:00:00+00:00"),
        row("well-a", "2025-01-02T00:00:00+00:00"),
    ])
    summary = report["stations"][0]["interval_summary"]
    assert summary["cadence_assessment"] == "mostly_near_expected_interval"
    assert summary["within_tolerance_interval_pct"] == 100.0
    assert summary["interval_hours_distribution"] == {
        "minimum": 6.0, "p50": 6.0, "p90": 6.0, "maximum": 6.0
    }


def test_sparse_station_is_not_given_a_confident_cadence_label():
    report = profile_telemetry_intervals([
        row("well-a", "2025-01-01T00:00:00+00:00"),
        row("well-a", "2025-01-01T06:00:00+00:00"),
    ])
    summary = report["stations"][0]["interval_summary"]
    assert summary["cadence_assessment"] == "insufficient_intervals_for_assessment"
    assert summary["within_tolerance_interval_pct"] == 100.0


def test_mixed_interval_pattern_is_labelled_without_repair():
    report = profile_telemetry_intervals([
        row("well-a", "2025-01-01T00:00:00+00:00"),
        row("well-a", "2025-01-01T06:00:00+00:00"),
        row("well-a", "2025-01-01T12:00:00+00:00"),
        row("well-a", "2025-01-01T15:00:00+00:00"),
        row("well-a", "2025-01-01T21:00:00+00:00"),
    ])
    summary = report["stations"][0]["interval_summary"]
    assert summary["cadence_assessment"] == "mixed_interval_regularity"
    assert summary["within_tolerance_interval_pct"] == 75.0
    assert report["timestamps_synthesized"] is False
