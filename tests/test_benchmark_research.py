import csv
import json

import pytest

from netresilience.benchmark import (
    compare_benchmark_reports,
    save_comparison_report,
)


def write_report(path, report):
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def single_report(
    host="192.0.2.10",
    port=5201,
    duration=10,
    parallel=1,
    throughput=100.0,
    latency=20.0,
    packet_loss=0.0,
):
    return {
        "project": "NetResilience",
        "host": host,
        "throughput": {
            "host": host,
            "port": port,
            "duration": duration,
            "parallel": parallel,
            "received_mbps": throughput,
        },
        "latency": {
            "average_ms": latency,
            "packet_loss_percent": packet_loss,
        },
    }


def test_all_packets_lost_comparison(tmp_path):
    baseline = write_report(
        tmp_path / "baseline.json",
        single_report(latency=20.0, packet_loss=0.0),
    )

    comparison = write_report(
        tmp_path / "comparison.json",
        single_report(latency=None, packet_loss=100.0),
    )

    result = compare_benchmark_reports(baseline, comparison)

    assert result["comparison"]["latency_ms"] is None
    assert result["comparison"]["packet_loss_percent"] == 100.0
    assert result["changes"]["latency_percentage"] is None
    assert result["changes"]["packet_loss_reduced"] is False


def test_packet_loss_reduction(tmp_path):
    baseline = write_report(
        tmp_path / "baseline.json",
        single_report(packet_loss=10.0),
    )

    comparison = write_report(
        tmp_path / "comparison.json",
        single_report(packet_loss=5.0),
    )

    result = compare_benchmark_reports(baseline, comparison)

    assert result["changes"]["packet_loss_percentage"] == -50.0
    assert result["changes"]["packet_loss_reduced"] is True


def test_zero_packet_loss_baseline(tmp_path):
    baseline = write_report(
        tmp_path / "baseline.json",
        single_report(packet_loss=0.0),
    )

    comparison = write_report(
        tmp_path / "comparison.json",
        single_report(packet_loss=2.0),
    )

    result = compare_benchmark_reports(baseline, comparison)

    assert result["changes"]["packet_loss_percentage"] is None
    assert result["changes"]["packet_loss_reduced"] is False


def test_configuration_mismatch_warning(tmp_path):
    baseline = write_report(
        tmp_path / "baseline.json",
        single_report(host="192.0.2.10", parallel=1),
    )

    comparison = write_report(
        tmp_path / "comparison.json",
        single_report(host="192.0.2.20", parallel=4),
    )

    result = compare_benchmark_reports(baseline, comparison)

    assert result["compatibility"]["status"] == "DIFFERENT_CONFIGURATION"
    assert len(result["compatibility"]["warnings"]) >= 1


def test_repeated_report_with_missing_latency(tmp_path):
    baseline_data = {
        "results": [
            {
                "throughput": {"received_mbps": 100.0},
                "latency": {
                    "average_ms": None,
                    "packet_loss_percent": 100.0,
                },
            },
            {
                "throughput": {"received_mbps": 120.0},
                "latency": {
                    "average_ms": None,
                    "packet_loss_percent": 100.0,
                },
            },
        ]
    }

    comparison_data = {
        "results": [
            {
                "throughput": {"received_mbps": 150.0},
                "latency": {
                    "average_ms": 30.0,
                    "packet_loss_percent": 0.0,
                },
            }
        ]
    }

    baseline = write_report(tmp_path / "baseline.json", baseline_data)
    comparison = write_report(tmp_path / "comparison.json", comparison_data)

    result = compare_benchmark_reports(baseline, comparison)

    assert result["baseline"]["throughput_mbps"] == 110.0
    assert result["baseline"]["latency_ms"] is None
    assert result["changes"]["latency_percentage"] is None
    assert result["changes"]["packet_loss_reduced"] is True


def test_empty_repeated_report_rejected(tmp_path):
    baseline = write_report(
        tmp_path / "baseline.json",
        {"results": []},
    )

    comparison = write_report(
        tmp_path / "comparison.json",
        single_report(),
    )

    with pytest.raises(ValueError):
        compare_benchmark_reports(baseline, comparison)


def test_comparison_csv_contains_packet_loss(tmp_path):
    baseline = write_report(
        tmp_path / "baseline.json",
        single_report(packet_loss=5.0),
    )

    comparison = write_report(
        tmp_path / "comparison.json",
        single_report(packet_loss=2.0),
    )

    result = compare_benchmark_reports(baseline, comparison)
    json_path, csv_path = save_comparison_report(
        result,
        output_dir=tmp_path / "reports",
    )

    assert json_path.is_file()
    assert csv_path.is_file()

    with csv_path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    categories = [row["category"] for row in rows]

    assert "Packet Loss %" in categories
    assert all(row["compatibility_status"] for row in rows)
