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


def test_benchmark_metrics_keep_distinct_meanings():
    reports = [{
        "file": "benchmark.json",
        "content": {
            "throughput": {"received_mbps": 100, "sent_mbps": 95, "sender_retransmissions": 4},
            "latency": {
                "average_ms": 12, "min_ms": 8, "max_ms": 20,
                "jitter_ms": 2, "packet_loss_percent": 1,
            },
        },
    }]
    result = analyze_reports(reports)
    metrics = result["metrics"]
    assert metrics["received_throughput_mbps"]["mean"] == 100
    assert metrics["sent_throughput_mbps"]["mean"] == 95
    assert metrics["average_latency_ms"]["mean"] == 12
    assert metrics["jitter_ms"]["mean"] == 2
    assert metrics["packet_loss_percent"]["mean"] == 1
    assert metrics["sender_retransmissions"]["mean"] == 4


def test_baseline_and_impaired_values_are_not_merged():
    result = analyze_reports([{
        "file": "resilience.json",
        "content": {
            "analysis": {
                "throughput_baseline_mbps": 100,
                "throughput_impaired_mbps": 40,
                "latency_baseline_ms": 5,
                "latency_impaired_ms": 20,
            }
        },
    }])
    metrics = result["metrics"]
    assert metrics["baseline_throughput_mbps"]["mean"] == 100
    assert metrics["impaired_throughput_mbps"]["mean"] == 40
    assert metrics["baseline_latency_ms"]["mean"] == 5
    assert metrics["impaired_latency_ms"]["mean"] == 20


def test_multiple_source_reports_are_not_pooled():
    result = analyze_reports([
        {"file": "reno.json", "content": {"throughput_mbps": 50}},
        {"file": "cubic.json", "content": {"throughput_mbps": 150}},
    ])
    assert result["metrics"] == {}
    assert len(result["groups"]) == 2
    assert result["groups"][0]["metrics"]["throughput_mbps"]["mean"] == 50
    assert result["groups"][1]["metrics"]["throughput_mbps"]["mean"] == 150


def test_congestion_runs_keep_per_source_group():
    result = analyze_reports([{
        "file": "congestion.json",
        "content": {
            "results": [{
                "algorithm": "cubic",
                "runs": [
                    {"throughput_mbps": 100, "latency_avg_ms": 10},
                    {"throughput_mbps": 120, "latency_avg_ms": 12},
                ],
                "summary": {"throughput_mbps": {"mean": 110}},
            }]
        },
    }])
    metrics = result["metrics"]
    assert metrics["throughput_mbps"]["count"] == 2
    assert metrics["throughput_mbps"]["mean"] == 110
    assert metrics["average_latency_ms"]["count"] == 2


def test_no_recognized_metrics():
    result = analyze_reports([{"file": "empty.json", "content": {"message": "no metrics"}}])
    assert result["metrics"] == {}
    assert result["observations"]


def test_non_finite_values_are_ignored():
    result = analyze_reports([{"file": "bad.json", "content": {"throughput_mbps": float("inf")}}])
    assert result["metrics"] == {}


def test_algorithms_in_same_report_are_not_pooled():
    result = analyze_reports([{
        "file": "comparison.json",
        "content": {
            "results": [
                {"algorithm": "reno", "runs": [{"throughput_mbps": 40}, {"throughput_mbps": 60}]},
                {"algorithm": "cubic", "runs": [{"throughput_mbps": 140}, {"throughput_mbps": 160}]},
            ]
        },
    }])
    assert len(result["groups"]) == 2
    assert result["groups"][0]["context"]["algorithm"] == "reno"
    assert result["groups"][0]["metrics"]["throughput_mbps"]["mean"] == 50
    assert result["groups"][1]["context"]["algorithm"] == "cubic"
    assert result["groups"][1]["metrics"]["throughput_mbps"]["mean"] == 150
