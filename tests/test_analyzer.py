import pytest

from netresilience.analyzer import analyze_reports, summarize_values


def test_statistics():
    result = summarize_values([10, 20, 30])
    assert result["count"] == 3
    assert result["mean"] == 20
    assert result["median"] == 20
    assert result["min"] == 10
    assert result["max"] == 30
    assert result["stddev"] == pytest.approx(10)


def test_empty_statistics():
    result = summarize_values([])
    assert result["count"] == 0
    assert result["mean"] is None


def test_benchmark_report_analysis():
    reports = [{
        "file": "benchmark.json",
        "content": {
            "throughput": {
                "received_mbps": 100,
                "sender_retransmissions": 4,
            },
            "latency": {
                "average_ms": 12,
                "jitter_ms": 2,
                "packet_loss_percent": 1,
            },
        },
    }]

    result = analyze_reports(reports)
    assert result["metrics"]["throughput_mbps"]["mean"] == 100
    assert result["metrics"]["latency_ms"]["mean"] == 12
    assert result["metrics"]["jitter_ms"]["mean"] == 2
    assert result["metrics"]["packet_loss_percent"]["mean"] == 1
    assert result["metrics"]["retransmissions"]["mean"] == 4


def test_congestion_report_analysis():
    reports = [{
        "file": "congestion.json",
        "content": {
            "results": [{
                "algorithm": "cubic",
                "runs": [
                    {"throughput_mbps": 100, "latency_avg_ms": 10},
                    {"throughput_mbps": 120, "latency_avg_ms": 12},
                ],
                "summary": {
                    "throughput_mbps": {"mean": 110},
                },
            }],
        },
    }]

    result = analyze_reports(reports)
    assert result["metrics"]["throughput_mbps"]["count"] == 2
    assert result["metrics"]["throughput_mbps"]["mean"] == 110
    assert result["metrics"]["latency_ms"]["count"] == 2


def test_no_recognized_metrics():
    result = analyze_reports([{
        "file": "empty.json",
        "content": {"message": "no metrics"},
    }])
    assert result["metrics"] == {}
    assert result["observations"]


def test_non_finite_values_are_ignored():
    reports = [{
        "file": "bad.json",
        "content": {"throughput_mbps": float("inf")},
    }]
    result = analyze_reports(reports)
    assert result["metrics"] == {}
