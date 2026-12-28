import json
import subprocess

import pytest

from netresilience import benchmark


def fake_completed_process(stdout, returncode=0, stderr=""):
    return subprocess.CompletedProcess(
        args=["mock-command"],
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


def test_measure_tcp_throughput(monkeypatch):
    payload = {
        "end": {
            "sum_sent": {
                "bytes": 1000,
                "bits_per_second": 800000,
                "retransmits": 2
            },
            "sum_received": {
                "bytes": 900,
                "bits_per_second": 720000
            }
        }
    }

    monkeypatch.setattr(benchmark.shutil, "which", lambda _: "/usr/bin/iperf3")
    monkeypatch.setattr(
        benchmark.subprocess,
        "run",
        lambda *args, **kwargs: fake_completed_process(json.dumps(payload))
    )

    result = benchmark.measure_tcp_throughput(
        host="192.0.2.10",
        duration=5
    )

    assert result["host"] == "192.0.2.10"
    assert result["sent_bytes"] == 1000
    assert result["received_bytes"] == 900
    assert result["sent_mbps"] == pytest.approx(0.8)
    assert result["received_mbps"] == pytest.approx(0.72)


def test_measure_latency(monkeypatch):
    output = """
64 bytes from 192.0.2.10: icmp_seq=1 ttl=64 time=1.00 ms
64 bytes from 192.0.2.10: icmp_seq=2 ttl=64 time=2.00 ms
64 bytes from 192.0.2.10: icmp_seq=3 ttl=64 time=3.00 ms
"""

    monkeypatch.setattr(benchmark.shutil, "which", lambda _: "/usr/bin/ping")
    monkeypatch.setattr(
        benchmark.subprocess,
        "run",
        lambda *args, **kwargs: fake_completed_process(output)
    )

    result = benchmark.measure_latency("192.0.2.10", count=3)

    assert result["host"] == "192.0.2.10"
    assert result["received"] == 3
    assert result["min_ms"] == pytest.approx(1.0)
    assert result["max_ms"] == pytest.approx(3.0)
    assert result["avg_ms"] == pytest.approx(2.0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"duration": 0},
        {"duration": 3601},
        {"interval": 0},
        {"parallel": 0},
        {"parallel": 17},
    ]
)
def test_throughput_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        benchmark.measure_tcp_throughput(
            host="192.0.2.10",
            **kwargs
        )


@pytest.mark.parametrize("count", [0, -1])
def test_latency_rejects_invalid_count(count):
    with pytest.raises(ValueError):
        benchmark.measure_latency("192.0.2.10", count=count)


def test_save_benchmark_report(tmp_path):
    result = {
        "host": "192.0.2.10",
        "throughput": {
            "received_mbps": 10.5
        },
        "latency": {
            "avg_ms": 2.5
        }
    }

    json_file, csv_file = benchmark.save_benchmark_report(
        result,
        output_dir=tmp_path
    )

    assert json_file.exists()
    assert csv_file.exists()

    saved = json.loads(json_file.read_text())
    assert saved["host"] == "192.0.2.10"


def test_summarize_repeated_benchmark():
    experiment = {
        "results": [
            {
                "throughput": {"received_mbps": 10},
                "latency": {"avg_ms": 2}
            },
            {
                "throughput": {"received_mbps": 20},
                "latency": {"avg_ms": 4}
            },
            {
                "throughput": {"received_mbps": 30},
                "latency": {"avg_ms": 6}
            }
        ]
    }

    summary = benchmark.summarize_repeated_benchmark(experiment)

    assert summary["throughput"]["mean"] == pytest.approx(20)
    assert summary["throughput"]["median"] == pytest.approx(20)
    assert summary["latency"]["mean"] == pytest.approx(4)


def test_compare_benchmark_reports(tmp_path):
    baseline = {
        "throughput": {"received_mbps": 10},
        "latency": {"avg_ms": 5}
    }

    comparison = {
        "throughput": {"received_mbps": 15},
        "latency": {"avg_ms": 4}
    }

    baseline_file = tmp_path / "baseline.json"
    comparison_file = tmp_path / "comparison.json"

    baseline_file.write_text(json.dumps(baseline))
    comparison_file.write_text(json.dumps(comparison))

    result = benchmark.compare_benchmark_reports(
        baseline_file,
        comparison_file
    )

    assert result["throughput_improved"] is True
    assert result["latency_improved"] is True
    assert result["throughput_change_percent"] == pytest.approx(50)
    assert result["latency_change_percent"] == pytest.approx(-20)


def test_run_repeated_benchmark(monkeypatch):
    calls = []

    def fake_run_benchmark(**kwargs):
        calls.append(kwargs)
        return {
            "throughput": {"received_mbps": 10},
            "latency": {"avg_ms": 2}
        }

    monkeypatch.setattr(
        benchmark,
        "run_benchmark",
        fake_run_benchmark
    )

    experiment = benchmark.run_repeated_benchmark(
        host="192.0.2.10",
        runs=3
    )

    assert len(calls) == 3
    assert len(experiment["results"]) == 3
    assert experiment["results"][0]["run"] == 1
    assert experiment["results"][2]["run"] == 3


def test_latency_quality_low_packet_loss():
    latency = {
        "packets_transmitted": 100,
        "packets_received": 100,
        "packet_loss_percent": 0.0,
        "average_ms": 5.0,
        "jitter_ms": 1.0
    }

    result = benchmark.analyze_latency_quality(latency)

    assert result["status"] == "LOW_PACKET_LOSS"
    assert result["assessment_type"] == "heuristic_observation"


def test_latency_quality_moderate_packet_loss():
    latency = {
        "packets_transmitted": 100,
        "packets_received": 98,
        "packet_loss_percent": 2.0,
        "average_ms": 10.0,
        "jitter_ms": 2.0
    }

    result = benchmark.analyze_latency_quality(latency)

    assert result["status"] == "MODERATE_PACKET_LOSS"


def test_latency_quality_high_packet_loss():
    latency = {
        "packets_transmitted": 100,
        "packets_received": 90,
        "packet_loss_percent": 10.0,
        "average_ms": 20.0,
        "jitter_ms": 5.0
    }

    result = benchmark.analyze_latency_quality(latency)

    assert result["status"] == "HIGH_PACKET_LOSS"


def test_latency_quality_no_response():
    latency = {
        "packets_transmitted": 10,
        "packets_received": 0,
        "packet_loss_percent": 100.0,
        "average_ms": None,
        "jitter_ms": None
    }

    result = benchmark.analyze_latency_quality(latency)

    assert result["status"] == "NO_RESPONSE"
    assert result["average_latency_ms"] is None


def test_latency_quality_incomplete_packet_loss():
    latency = {
        "packets_transmitted": 10,
        "packets_received": 5,
        "packet_loss_percent": None,
        "average_ms": 15.0,
        "jitter_ms": 3.0
    }

    result = benchmark.analyze_latency_quality(latency)

    assert result["status"] == "INCOMPLETE"


def test_latency_quality_high_variation():
    latency = {
        "packets_transmitted": 10,
        "packets_received": 10,
        "packet_loss_percent": 0.0,
        "average_ms": 15.0,
        "jitter_ms": 25.0
    }

    result = benchmark.analyze_latency_quality(latency)

    assert any(
        "variation is at least 20 ms" in observation
        for observation in result["observations"]
    )


def test_measure_latency_with_partial_packet_loss(monkeypatch):
    output = """
PING 192.0.2.10 (192.0.2.10) 56(84) bytes of data.
64 bytes from 192.0.2.10: icmp_seq=1 ttl=64 time=2.00 ms
64 bytes from 192.0.2.10: icmp_seq=3 ttl=64 time=4.00 ms

3 packets transmitted, 2 received, 33.3333% packet loss, time 2001ms
"""

    monkeypatch.setattr(
        benchmark.shutil,
        "which",
        lambda _: "/usr/bin/ping"
    )
    monkeypatch.setattr(
        benchmark.subprocess,
        "run",
        lambda *args, **kwargs: fake_completed_process(
            output,
            returncode=1
        )
    )

    result = benchmark.measure_latency(
        "192.0.2.10",
        count=3
    )

    assert result["packets_transmitted"] == 3
    assert result["packets_received"] == 2
    assert result["packet_loss_percent"] == pytest.approx(33.3333)
    assert result["successful_samples"] == 2
    assert result["average_ms"] == pytest.approx(3.0)


def test_measure_latency_with_complete_packet_loss(monkeypatch):
    output = """
PING 192.0.2.10 (192.0.2.10) 56(84) bytes of data.

3 packets transmitted, 0 received, 100% packet loss, time 2001ms
"""

    monkeypatch.setattr(
        benchmark.shutil,
        "which",
        lambda _: "/usr/bin/ping"
    )
    monkeypatch.setattr(
        benchmark.subprocess,
        "run",
        lambda *args, **kwargs: fake_completed_process(
            output,
            returncode=1
        )
    )

    result = benchmark.measure_latency(
        "192.0.2.10",
        count=3
    )

    assert result["packets_transmitted"] == 3
    assert result["packets_received"] == 0
    assert result["packet_loss_percent"] == 100.0
    assert result["successful_samples"] == 0
    assert result["average_ms"] is None
    assert result["min_ms"] is None
    assert result["max_ms"] is None


def test_compare_reports_packet_loss_reduced(tmp_path):
    baseline = {
        "throughput": {"received_mbps": 10},
        "latency": {
            "average_ms": 5,
            "packet_loss_percent": 5.0
        }
    }

    comparison = {
        "throughput": {"received_mbps": 12},
        "latency": {
            "average_ms": 4,
            "packet_loss_percent": 2.0
        }
    }

    baseline_file = tmp_path / "loss_baseline.json"
    comparison_file = tmp_path / "loss_comparison.json"

    baseline_file.write_text(json.dumps(baseline))
    comparison_file.write_text(json.dumps(comparison))

    result = benchmark.compare_benchmark_reports(
        baseline_file,
        comparison_file
    )

    assert result["changes"]["packet_loss_percentage"] == pytest.approx(-60)
    assert result["changes"]["packet_loss_reduced"] is True


def test_compare_reports_packet_loss_increased(tmp_path):
    baseline = {
        "throughput": {"received_mbps": 10},
        "latency": {
            "average_ms": 5,
            "packet_loss_percent": 1.0
        }
    }

    comparison = {
        "throughput": {"received_mbps": 12},
        "latency": {
            "average_ms": 4,
            "packet_loss_percent": 4.0
        }
    }

    baseline_file = tmp_path / "loss_baseline.json"
    comparison_file = tmp_path / "loss_comparison.json"

    baseline_file.write_text(json.dumps(baseline))
    comparison_file.write_text(json.dumps(comparison))

    result = benchmark.compare_benchmark_reports(
        baseline_file,
        comparison_file
    )

    assert result["changes"]["packet_loss_percentage"] == pytest.approx(300)
    assert result["changes"]["packet_loss_reduced"] is False


def test_compare_reports_without_packet_loss_data(tmp_path):
    baseline = {
        "throughput": {"received_mbps": 10},
        "latency": {"average_ms": 5}
    }

    comparison = {
        "throughput": {"received_mbps": 12},
        "latency": {"average_ms": 4}
    }

    baseline_file = tmp_path / "old_baseline.json"
    comparison_file = tmp_path / "old_comparison.json"

    baseline_file.write_text(json.dumps(baseline))
    comparison_file.write_text(json.dumps(comparison))

    result = benchmark.compare_benchmark_reports(
        baseline_file,
        comparison_file
    )

    assert result["changes"]["packet_loss_percentage"] is None
    assert result["changes"]["packet_loss_reduced"] is None


def test_compare_reports_zero_baseline_packet_loss(tmp_path):
    baseline = {
        "throughput": {"received_mbps": 10},
        "latency": {
            "average_ms": 5,
            "packet_loss_percent": 0.0
        }
    }

    comparison = {
        "throughput": {"received_mbps": 12},
        "latency": {
            "average_ms": 4,
            "packet_loss_percent": 2.0
        }
    }

    baseline_file = tmp_path / "zero_baseline.json"
    comparison_file = tmp_path / "zero_comparison.json"

    baseline_file.write_text(json.dumps(baseline))
    comparison_file.write_text(json.dumps(comparison))

    result = benchmark.compare_benchmark_reports(
        baseline_file,
        comparison_file
    )

    assert result["changes"]["packet_loss_percentage"] is None
    assert result["changes"]["packet_loss_reduced"] is False


def test_display_benchmark_handles_all_ping_samples_lost(capsys):
    result = {
        "host": "192.0.2.10",
        "throughput": {
            "sent_mbps": 1.0,
            "received_mbps": 1.0,
            "sent_bytes": 100,
            "received_bytes": 100,
            "sender_retransmissions": 0,
        },
        "latency": {
            "min_ms": None,
            "average_ms": None,
            "max_ms": None,
            "jitter_ms": None,
            "successful_samples": 0,
        },
    }

    benchmark.display_benchmark(result)
    output = capsys.readouterr().out

    assert output.count("N/A") == 4


def test_load_benchmark_config_limits_ping_count_to_100(tmp_path):
    config = {
        "duration_seconds": 10,
        "interval_seconds": 1,
        "parallel_streams": 1,
        "ping_count": 101,
        "runs": 1,
        "iperf3_port": 5201,
    }
    path = tmp_path / "benchmark.json"
    path.write_text(json.dumps(config))

    with pytest.raises(ValueError, match="ping_count must be between 1 and 100"):
        benchmark.load_benchmark_config(path)
