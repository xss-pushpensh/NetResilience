import argparse
import csv
import json
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from netresilience.benchmark import run_benchmark

SYSCTL_KEY = "net.ipv4.tcp_congestion_control"
AVAILABLE_KEY = "net.ipv4.tcp_available_congestion_control"


def _sysctl_read(key):
    result = subprocess.run(
        ["sysctl", "-n", key],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def get_congestion_algorithms():
    available = _sysctl_read(AVAILABLE_KEY).split()
    current = _sysctl_read(SYSCTL_KEY)

    return {
        "available": available,
        "current": current,
        "bbr_available": "bbr" in available,
    }


def _extract_metrics(report):
    throughput = report.get("throughput") or {}
    latency = report.get("latency") or {}

    return {
        "throughput_mbps": throughput.get("received_mbps"),
        "latency_avg_ms": latency.get("average_ms"),
        "latency_min_ms": latency.get("min_ms"),
        "latency_max_ms": latency.get("max_ms"),
        "retransmissions": throughput.get("sender_retransmissions"),
        "packet_loss_percent": latency.get("packet_loss_percent"),
    }


def _summarize(values):
    valid = [
        value for value in values
        if isinstance(value, (int, float))
    ]

    if not valid:
        return {"mean": None, "median": None, "min": None, "max": None}

    return {
        "mean": statistics.mean(valid),
        "median": statistics.median(valid),
        "min": min(valid),
        "max": max(valid),
    }


def run_congestion_experiment(
    host,
    algorithms=None,
    runs=3,
    port=5201,
    duration=10,
    interval=1,
    parallel=1,
    ping_count=10,
):
    if not host:
        raise ValueError("A benchmark server is required.")

    if not 1 <= runs <= 20:
        raise ValueError("runs must be between 1 and 20")

    if algorithms is None:
        algorithms = ["cubic", "reno"]

    algorithms = list(dict.fromkeys(algorithms))

    if not algorithms:
        raise ValueError("At least one algorithm is required.")

    available = _sysctl_read(AVAILABLE_KEY).split()
    original = _sysctl_read(SYSCTL_KEY)

    unsupported = [a for a in algorithms if a not in available]
    if unsupported:
        raise ValueError(
            "Unsupported algorithm(s): "
            + ", ".join(unsupported)
            + ". Available: "
            + ", ".join(available)
        )

    results = []

    for algorithm in algorithms:
        measurements = []

        for run_number in range(1, runs + 1):
            report = run_benchmark(
                host=host,
                port=port,
                duration=duration,
                interval=interval,
                parallel=parallel,
                ping_count=ping_count,
                congestion_control=algorithm,
            )

            measurements.append({
                "run": run_number,
                **_extract_metrics(report),
            })

        results.append({
            "algorithm": algorithm,
            "selection_method": "iperf3 per-socket -C option",
            "runs": measurements,
            "summary": {
                key: _summarize([m.get(key) for m in measurements])
                for key in (
                    "throughput_mbps",
                    "latency_avg_ms",
                    "retransmissions",
                    "packet_loss_percent",
                )
            },
        })

    current_after = _sysctl_read(SYSCTL_KEY)

    return {
        "project": "NetResilience",
        "report_type": "tcp_congestion_comparison",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "host": host,
        "port": port,
        "duration_seconds": duration,
        "runs_per_algorithm": runs,
        "original_algorithm": original,
        "algorithm_after_experiment": current_after,
        "host_setting_unchanged": original == current_after,
        "available_algorithms": available,
        "results": results,
        "limitations": [
            "The selected algorithm applies to the iperf3 client TCP socket.",
            "The server-side congestion-control algorithm is not changed.",
            "Sequential tests may be affected by changing network conditions.",
            "Results are specific to the tested kernel and environment.",
            "Short tests do not establish universal algorithm superiority.",
        ],
    }


def save_congestion_report(report, output_dir="results"):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = directory / f"congestion_{timestamp}.json"
    csv_path = directory / f"congestion_{timestamp}.csv"

    json_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        fields = [
            "algorithm", "run", "throughput_mbps",
            "latency_avg_ms", "latency_min_ms",
            "latency_max_ms", "retransmissions",
            "packet_loss_percent",
        ]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for item in report["results"]:
            for measurement in item["runs"]:
                writer.writerow({
                    "algorithm": item["algorithm"],
                    **measurement,
                })

    return str(json_path), str(csv_path)


def main():
    parser = argparse.ArgumentParser(
        description="Compare Linux TCP congestion-control algorithms"
    )
    parser.add_argument("--host", required=True)
    parser.add_argument("--algorithms", nargs="+", default=["cubic", "reno"])
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--port", type=int, default=5201)
    parser.add_argument("--duration", type=int, default=10)
    parser.add_argument("--interval", type=int, default=1)
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--ping-count", type=int, default=10)
    parser.add_argument("--output", default="results")
    args = parser.parse_args()

    try:
        report = run_congestion_experiment(
            host=args.host,
            algorithms=args.algorithms,
            runs=args.runs,
            port=args.port,
            duration=args.duration,
            interval=args.interval,
            parallel=args.parallel,
            ping_count=args.ping_count,
        )

        json_path, csv_path = save_congestion_report(
            report, args.output
        )

        print("\nTCP CONGESTION CONTROL COMPARISON")
        print("---------------------------------")

        for item in report["results"]:
            print(f"\nAlgorithm: {item['algorithm']}")
            print(
                "Mean throughput:",
                item["summary"]["throughput_mbps"]["mean"],
                "Mbps",
            )
            print(
                "Mean latency:",
                item["summary"]["latency_avg_ms"]["mean"],
                "ms",
            )
            print(
                "Mean retransmissions:",
                item["summary"]["retransmissions"]["mean"],
            )

        print("\nHost setting unchanged:", report["host_setting_unchanged"])
        print("Reports:")
        print(json_path)
        print(csv_path)

    except Exception as exc:
        parser.exit(1, f"Experiment failed: {exc}\n")


if __name__ == "__main__":
    main()
