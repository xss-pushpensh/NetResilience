"""TCP performance benchmarking for NetResilience."""

import csv
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def _run_command(command, timeout):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Command timed out: {command[0]}") from exc

    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(message or f"Command failed: {command[0]}")

    return result.stdout


def measure_tcp_throughput(
    host,
    port=5201,
    duration=10,
    interval=1,
    parallel=1,
    congestion_control=None
):
    """Measure TCP throughput using an existing iperf3 server."""

    if congestion_control is not None:
        if not isinstance(congestion_control, str) or not congestion_control.isalnum():
            raise ValueError("Invalid congestion-control algorithm.")

    if not host or not 1 <= port <= 65535:
        raise ValueError("A valid host and port are required.")

    if not 1 <= duration <= 3600:
        raise ValueError("Duration must be between 1 and 3600 seconds.")

    if not 1 <= interval <= duration:
        raise ValueError("Interval must be between 1 and duration.")

    if not 1 <= parallel <= 16:
        raise ValueError("Parallel streams must be between 1 and 16.")

    if not shutil.which("iperf3"):
        raise RuntimeError("iperf3 is not installed.")

    command = [
        "iperf3",
        "-c", host,
        "-p", str(port),
        "-t", str(duration),
        "-i", str(interval),
        "-P", str(parallel),
    ]

    if congestion_control is not None:
        command.extend(["-C", congestion_control])

    command.append("-J")
    output = _run_command(command, duration + 30)

    try:
        data = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RuntimeError("iperf3 returned invalid JSON.") from exc

    end = data.get("end", {})
    sent = end.get("sum_sent", {})
    received = end.get("sum_received", {})

    return {
        "host": host,
        "port": port,
        "duration_seconds": duration,
        "parallel_streams": parallel,
        "sent_bytes": sent.get("bytes"),
        "received_bytes": received.get("bytes"),
        "sent_mbps": (
            sent.get("bits_per_second", 0) / 1_000_000
        ),
        "received_mbps": (
            received.get("bits_per_second", 0) / 1_000_000
        ),
        "sender_retransmissions": sent.get("retransmits"),
        "iperf3_error": data.get("error")
    }



def measure_latency(host, count=10):
    """Measure RTT, packet loss and mean absolute RTT variation."""

    if not host:
        raise ValueError("A destination host is required.")

    if not isinstance(count, int) or not 1 <= count <= 100:
        raise ValueError("Ping count must be between 1 and 100.")

    if not shutil.which("ping"):
        raise RuntimeError("ping command is not installed.")

    process = subprocess.run(
        ["ping", "-n", "-c", str(count), "-W", "2", host],
        capture_output=True,
        text=True,
        timeout=count * 3 + 10,
        check=False
    )

    output = (process.stdout or "") + "\n" + (process.stderr or "")

    samples = [
        float(value)
        for value in re.findall(
            r"time[=<]([\d.]+)\s*ms",
            output
        )
    ]

    summary = re.search(
        r"(\d+)\s+packets?\s+transmitted,\s*"
        r"(\d+)\s+(?:packets?\s+)?received,\s*"
        r"([\d.]+)%\s+packet\s+loss",
        output,
        re.IGNORECASE
    )

    if summary:
        transmitted = int(summary.group(1))
        received = int(summary.group(2))
        packet_loss = float(summary.group(3))
    else:
        transmitted = count
        received = len(samples)
        packet_loss = (
            ((transmitted - received) / transmitted) * 100
            if transmitted else None
        )

    differences = [
        abs(samples[index] - samples[index - 1])
        for index in range(1, len(samples))
    ]

    minimum = min(samples) if samples else None
    maximum = max(samples) if samples else None
    average = sum(samples) / len(samples) if samples else None

    jitter = (
        sum(differences) / len(differences)
        if differences else (0.0 if samples else None)
    )

    return {
        "host": host,
        "successful_samples": len(samples),
        "requested_samples": count,
        "received": received,
        "packets_received": received,
        "packets_transmitted": transmitted,
        "packet_loss_percent": packet_loss,
        "min_ms": minimum,
        "max_ms": maximum,
        "average_ms": average,
        "avg_ms": average,
        "jitter_ms": jitter,
        "samples_ms": samples,
        "ping_return_code": process.returncode
    }


def run_benchmark(
    host,
    port=5201,
    duration=10,
    interval=1,
    parallel=1,
    ping_count=10,
    congestion_control=None
):
    """Run TCP throughput and latency measurements."""

    if congestion_control is None:
        throughput = measure_tcp_throughput(
            host, port, duration, interval, parallel
        )
    else:
        throughput = measure_tcp_throughput(
            host, port, duration, interval, parallel,
            congestion_control=congestion_control
        )

    latency = measure_latency(host, ping_count)

    return {
        "project": "NetResilience",
        "report_type": "TCP Performance Benchmark",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "host": host,
        "throughput": throughput,
        "latency": latency,
        "latency_assessment": analyze_latency_quality(latency),
        "environment": collect_benchmark_environment()
    }



def save_benchmark_report(result, output_dir="results"):
    """Save benchmark results as JSON and CSV."""

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    json_path = directory / f"tcp_benchmark_{timestamp}.json"
    csv_path = directory / f"tcp_benchmark_{timestamp}.csv"

    json_path.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    throughput = result.get("throughput") or {}
    latency = result.get("latency") or {}

    fields = [
        "host",
        "sent_mbps",
        "received_mbps",
        "sent_bytes",
        "received_bytes",
        "sender_retransmissions",
        "latency_min_ms",
        "latency_avg_ms",
        "latency_max_ms",
        "jitter_ms",
        "packet_loss_percent"
    ]

    row = {
        "host": result.get("host"),
        "sent_mbps": throughput.get("sent_mbps"),
        "received_mbps": throughput.get("received_mbps"),
        "sent_bytes": throughput.get("sent_bytes"),
        "received_bytes": throughput.get("received_bytes"),
        "sender_retransmissions": throughput.get(
            "sender_retransmissions"
        ),
        "latency_min_ms": latency.get("min_ms"),
        "latency_avg_ms": latency.get(
            "average_ms", latency.get("avg_ms")
        ),
        "latency_max_ms": latency.get("max_ms"),
        "jitter_ms": latency.get("jitter_ms"),
        "packet_loss_percent": latency.get("packet_loss_percent")
    }

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)

    return json_path, csv_path


def display_benchmark(result):
    """Display benchmark results."""

    throughput = result["throughput"]
    latency = result["latency"]

    print("\n========== NetResilience TCP Benchmark ==========")
    print(f"Destination              : {result['host']}")
    print("\nTCP Throughput:")
    print(f"  Sent                   : {throughput['sent_mbps']:.2f} Mbps")
    print(f"  Received               : {throughput['received_mbps']:.2f} Mbps")
    print(f"  Sent bytes             : {throughput['sent_bytes']}")
    print(f"  Received bytes         : {throughput['received_bytes']}")
    print(f"  Sender retransmissions : {throughput['sender_retransmissions']}")

    print("\nLatency:")
    def latency_value(value):
        return "N/A" if value is None else f"{value:.2f} ms"

    print(f"  Minimum                : {latency_value(latency.get('min_ms'))}")
    print(f"  Average                : {latency_value(latency.get('average_ms', latency.get('avg_ms')))}")
    print(f"  Maximum                : {latency_value(latency.get('max_ms'))}")
    print(f"  Mean absolute variation: {latency_value(latency.get('jitter_ms'))}")
    print(f"  Successful samples     : {latency['successful_samples']}")
    print("==================================================")


def collect_system_metadata():
    """Collect system information for reproducible experiments."""

    import platform
    import socket

    return {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "system": platform.system(),
        "kernel_release": platform.release(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "processor": platform.processor()
    }


def run_repeated_benchmark(
    host,
    runs=3,
    port=5201,
    duration=10,
    interval=1,
    parallel=1,
    ping_count=10
):
    """Execute multiple benchmark runs and preserve individual results."""

    if not 1 <= runs <= 20:
        raise ValueError("Runs must be between 1 and 20.")

    experiment_id = datetime.now(timezone.utc).strftime(
        "NR-%Y%m%d-%H%M%S"
    )

    results = []

    for run_number in range(1, runs + 1):
        print(f"\nStarting benchmark run {run_number}/{runs}")

        result = run_benchmark(
            host=host,
            port=port,
            duration=duration,
            interval=interval,
            parallel=parallel,
            ping_count=ping_count
        )

        result["experiment_id"] = experiment_id
        result["run_number"] = run_number
        result["run"] = run_number
        results.append(result)

    return {
        "project": "NetResilience",
        "report_type": "Repeated TCP Performance Experiment",
        "experiment_id": experiment_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "system": collect_system_metadata(),
        "configuration": {
            "host": host,
            "port": port,
            "runs": runs,
            "duration_seconds": duration,
            "interval_seconds": interval,
            "parallel_streams": parallel,
            "ping_count": ping_count
        },
        "results": results
    }


def save_repeated_benchmark_report(
    experiment,
    output_dir="results"
):
    """Save repeated experiment results as JSON and CSV."""

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    experiment_id = experiment["experiment_id"]

    json_path = directory / f"{experiment_id}.json"
    csv_path = directory / f"{experiment_id}.csv"

    json_path.write_text(
        json.dumps(experiment, indent=4),
        encoding="utf-8"
    )

    fields = [
        "experiment_id",
        "run_number",
        "host",
        "sent_mbps",
        "received_mbps",
        "sent_bytes",
        "received_bytes",
        "sender_retransmissions",
        "latency_min_ms",
        "latency_avg_ms",
        "latency_max_ms",
        "jitter_ms"
    ]

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for result in experiment["results"]:
            throughput = result["throughput"]
            latency = result["latency"]

            writer.writerow({
                "experiment_id": experiment_id,
                "run_number": result["run_number"],
                "host": result["host"],
                "sent_mbps": throughput["sent_mbps"],
                "received_mbps": throughput["received_mbps"],
                "sent_bytes": throughput["sent_bytes"],
                "received_bytes": throughput["received_bytes"],
                "sender_retransmissions": throughput[
                    "sender_retransmissions"
                ],
                "latency_min_ms": latency["min_ms"],
                "latency_avg_ms": latency["average_ms"],
                "latency_max_ms": latency["max_ms"],
                "jitter_ms": latency["jitter_ms"]
            })

    return json_path, csv_path



def summarize_repeated_benchmark(experiment):
    """Calculate descriptive statistics across benchmark runs."""

    import statistics

    results = experiment.get("results", [])

    if not results:
        raise ValueError("Experiment contains no benchmark results.")

    def valid_values(values):
        return [
            value for value in values
            if isinstance(value, (int, float))
            and not isinstance(value, bool)
        ]

    throughputs = valid_values([
        (item.get("throughput") or {}).get("received_mbps")
        for item in results
        if isinstance(item, dict)
    ])

    latencies = valid_values([
        (item.get("latency") or {}).get(
            "average_ms",
            (item.get("latency") or {}).get("avg_ms")
        )
        for item in results
        if isinstance(item, dict)
    ])

    def describe(values):
        if not values:
            return {
                "mean": None,
                "median": None,
                "min": None,
                "max": None,
                "stdev": None
            }

        return {
            "mean": statistics.mean(values),
            "median": statistics.median(values),
            "min": min(values),
            "max": max(values),
            "stdev": (
                statistics.stdev(values)
                if len(values) > 1 else 0.0
            )
        }

    throughput_summary = describe(throughputs)
    latency_summary = describe(latencies)

    return {
        "throughput": throughput_summary,
        "latency": latency_summary,
        "throughput_mbps": throughput_summary,
        "latency_ms": latency_summary
    }


def compare_benchmark_reports(first_file, second_file):
    """Safely compare single-run and repeated TCP benchmark reports."""

    import math

    def load_report(filename):
        report_path = Path(filename)

        if not report_path.is_file():
            raise FileNotFoundError(
                f"Report not found: {report_path}"
            )

        try:
            report = json.loads(
                report_path.read_text(encoding="utf-8")
            )
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON report: {report_path}"
            ) from exc

        if not isinstance(report, dict):
            raise ValueError(
                f"Report must contain a JSON object: {report_path}"
            )

        return report

    first = load_report(first_file)
    second = load_report(second_file)

    def valid_number(value):
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )

    def average(values):
        valid = [value for value in values if valid_number(value)]
        return sum(valid) / len(valid) if valid else None

    def extract_metrics(report):
        if "results" in report:
            results = report["results"]

            if not isinstance(results, list) or not results:
                raise ValueError(
                    "Repeated benchmark report contains no results."
                )

            throughput = []
            latency = []
            packet_losses = []

            for item in results:
                if not isinstance(item, dict):
                    continue

                throughput_data = item.get("throughput") or {}
                latency_data = item.get("latency") or {}

                if not isinstance(throughput_data, dict):
                    continue

                if not isinstance(latency_data, dict):
                    latency_data = {}

                throughput_value = throughput_data.get("received_mbps")
                latency_value = latency_data.get("average_ms")
                loss_value = latency_data.get("packet_loss_percent")

                if valid_number(throughput_value):
                    throughput.append(throughput_value)

                if valid_number(latency_value):
                    latency.append(latency_value)

                if valid_number(loss_value):
                    packet_losses.append(loss_value)

            if not throughput:
                raise ValueError(
                    "Report contains no valid throughput measurements."
                )

            return {
                "throughput_mbps": average(throughput),
                "latency_ms": average(latency),
                "packet_loss_percent": average(packet_losses),
                "runs": len(results)
            }

        throughput = report.get("throughput")
        latency = report.get("latency")

        if not isinstance(throughput, dict):
            raise ValueError(
                "Single-run report is missing throughput data."
            )

        if not isinstance(latency, dict):
            latency = {}

        throughput_value = throughput.get("received_mbps")

        if not valid_number(throughput_value):
            raise ValueError(
                "Single-run report has invalid throughput data."
            )

        latency_value = latency.get("average_ms", latency.get("avg_ms"))
        loss_value = latency.get("packet_loss_percent")

        return {
            "throughput_mbps": throughput_value,
            "latency_ms": (
                latency_value if valid_number(latency_value) else None
            ),
            "packet_loss_percent": (
                loss_value if valid_number(loss_value) else None
            ),
            "runs": 1
        }

    first_metrics = extract_metrics(first)
    second_metrics = extract_metrics(second)

    def percentage_change(old, new):
        if not valid_number(old) or not valid_number(new):
            return None

        if old == 0:
            return None

        return ((new - old) / old) * 100

    first_loss = first_metrics["packet_loss_percent"]
    second_loss = second_metrics["packet_loss_percent"]

    first_latency = first_metrics["latency_ms"]
    second_latency = second_metrics["latency_ms"]

    first_throughput = first_metrics["throughput_mbps"]
    second_throughput = second_metrics["throughput_mbps"]

    # Compare experimental conditions when metadata is available.
    def get_experiment_context(report):
        configuration = report.get("configuration") or {}
        throughput = report.get("throughput") or {}

        if not isinstance(configuration, dict):
            configuration = {}

        if not isinstance(throughput, dict):
            throughput = {}

        return {
            "host": (
                report.get("host")
                or configuration.get("host")
                or throughput.get("host")
            ),
            "port": (
                throughput.get("port")
                or configuration.get("port")
                or configuration.get("iperf3_port")
            ),
            "duration": (
                throughput.get("duration")
                or throughput.get("duration_seconds")
                or configuration.get("duration")
                or configuration.get("duration_seconds")
            ),
            "parallel": (
                throughput.get("parallel")
                or throughput.get("parallel_streams")
                or configuration.get("parallel")
                or configuration.get("parallel_streams")
            )
        }

    first_context = get_experiment_context(first)
    second_context = get_experiment_context(second)

    compatibility_warnings = []
    compared_fields = []

    for field in ("host", "port", "duration", "parallel"):
        old_value = first_context[field]
        new_value = second_context[field]

        if old_value is None or new_value is None:
            compatibility_warnings.append(
                f"{field}: metadata missing; equivalence cannot be confirmed."
            )
            continue

        compared_fields.append(field)

        if old_value != new_value:
            compatibility_warnings.append(
                f"{field}: baseline={old_value}, comparison={new_value}."
            )

    compatibility = {
        "status": (
            "DIFFERENT_CONFIGURATION"
            if any(
                first_context[field] is not None
                and second_context[field] is not None
                and first_context[field] != second_context[field]
                for field in ("host", "port", "duration", "parallel")
            )
            else (
                "INCOMPLETE_METADATA"
                if compatibility_warnings
                else "MATCHED_CHECKED_FIELDS"
            )
        ),
        "checked_fields": compared_fields,
        "warnings": compatibility_warnings,
        "note": (
            "Matching these fields does not guarantee identical "
            "hardware, network conditions, or system load."
        )
    }

    return {
        "project": "NetResilience",
        "report_type": "TCP Benchmark Comparison",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "compatibility": compatibility,

        "baseline": {
            "file": str(first_file),
            **first_metrics
        },

        "comparison": {
            "file": str(second_file),
            **second_metrics
        },

        "throughput_improved": (
            second_metrics["throughput_mbps"]
            > first_metrics["throughput_mbps"]
        ),
        "latency_improved": (
            second_metrics["latency_ms"] < first_metrics["latency_ms"]
            if first_metrics["latency_ms"] is not None
            and second_metrics["latency_ms"] is not None
            else None
        ),
        "changes": {
            "throughput_percentage": percentage_change(
                first_throughput,
                second_throughput
            ),

            "latency_percentage": percentage_change(
                first_latency,
                second_latency
            ),

            "packet_loss_percentage": percentage_change(
                first_loss,
                second_loss
            ),

            "throughput_improved": (
                second_throughput > first_throughput
            ),

            "latency_improved": (
                second_latency < first_latency
                if first_latency is not None and second_latency is not None
                else None
            ),

            "packet_loss_reduced": (
                second_loss < first_loss
                if first_loss is not None and second_loss is not None
                else None
            )
        }
    }


def save_comparison_report(comparison, output_dir="results"):
    """Save benchmark comparison as JSON and CSV."""

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    json_path = directory / f"tcp_comparison_{timestamp}.json"
    csv_path = directory / f"tcp_comparison_{timestamp}.csv"

    json_path.write_text(
        json.dumps(comparison, indent=4),
        encoding="utf-8"
    )

    baseline = comparison.get("baseline", {})
    current = comparison.get("comparison", {})
    changes = comparison.get("changes", {})
    compatibility = comparison.get("compatibility", {})

    compatibility_status = compatibility.get("status", "N/A")

    fields = [
        "category",
        "baseline",
        "comparison",
        "change_percentage",
        "interpretation",
        "compatibility_status"
    ]

    rows = [
        {
            "category": "Throughput Mbps",
            "baseline": baseline.get("throughput_mbps"),
            "comparison": current.get("throughput_mbps"),
            "change_percentage": changes.get("throughput_percentage"),
            "interpretation": (
                "Improved" if changes.get("throughput_improved")
                else "Not improved"
            )
        },
        {
            "category": "Latency ms",
            "baseline": baseline.get("latency_ms"),
            "comparison": current.get("latency_ms"),
            "change_percentage": changes.get("latency_percentage"),
            "interpretation": (
                "Improved" if changes.get("latency_improved")
                else "Not improved"
            )
        },
        {
            "category": "Packet Loss %",
            "baseline": baseline.get("packet_loss_percent"),
            "comparison": current.get("packet_loss_percent"),
            "change_percentage": changes.get("packet_loss_percentage"),
            "interpretation": (
                "Reduced" if changes.get("packet_loss_reduced")
                else "Not reduced"
            )
        }
    ]

    for row in rows:
        row["compatibility_status"] = compatibility_status

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    return json_path, csv_path


def display_comparison(comparison):
    """Display benchmark comparison and research warnings."""

    baseline = comparison.get("baseline", {})
    current = comparison.get("comparison", {})
    changes = comparison.get("changes", {})
    compatibility = comparison.get("compatibility", {})

    def display_value(value, suffix=""):
        if value is None:
            return "N/A"
        return f"{value:.2f}{suffix}"

    print("\n========== TCP BENCHMARK COMPARISON ==========")

    print("\nThroughput:")
    print(f"  Baseline     : {display_value(baseline.get('throughput_mbps'), ' Mbps')}")
    print(f"  Comparison   : {display_value(current.get('throughput_mbps'), ' Mbps')}")
    print(f"  Change       : {display_value(changes.get('throughput_percentage'), ' %')}")

    print("\nLatency:")
    print(f"  Baseline     : {display_value(baseline.get('latency_ms'), ' ms')}")
    print(f"  Comparison   : {display_value(current.get('latency_ms'), ' ms')}")
    print(f"  Change       : {display_value(changes.get('latency_percentage'), ' %')}")

    print("\nPacket Loss:")
    print(f"  Baseline     : {display_value(baseline.get('packet_loss_percent'), ' %')}")
    print(f"  Comparison   : {display_value(current.get('packet_loss_percent'), ' %')}")
    print(f"  Change       : {display_value(changes.get('packet_loss_percentage'), ' %')}")

    print("\nInterpretation:")
    print(f"  Throughput improved : {changes.get('throughput_improved', 'N/A')}")
    print(f"  Latency improved    : {changes.get('latency_improved', 'N/A')}")
    print(f"  Packet loss reduced : {changes.get('packet_loss_reduced', 'N/A')}")

    print("\nExperiment Compatibility:")
    print(f"  Status: {compatibility.get('status', 'N/A')}")

    warnings = compatibility.get("warnings", [])

    if warnings:
        for warning in warnings:
            print(f"  WARNING: {warning}")
    else:
        print("  No differences detected in checked configuration fields.")

    print("\nNote:")
    print("  Matching configuration fields do not guarantee identical")
    print("  hardware, CPU load, kernel state, or network conditions.")

    print("===============================================")


def load_benchmark_config(config_file):
    """
    Load and validate a benchmark configuration JSON file.
    """
    config_path = Path(config_file)

    if not config_path.is_file():
        raise FileNotFoundError(
            f"Benchmark configuration not found: {config_path}"
        )

    try:
        config = json.loads(config_path.read_text())
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid benchmark JSON configuration: {exc}"
        ) from exc

    required_fields = {
        "duration_seconds",
        "interval_seconds",
        "parallel_streams",
        "ping_count",
        "runs",
        "iperf3_port",
    }

    missing = required_fields - config.keys()

    if missing:
        raise ValueError(
            "Missing benchmark configuration fields: "
            + ", ".join(sorted(missing))
        )

    duration = config["duration_seconds"]
    interval = config["interval_seconds"]
    parallel = config["parallel_streams"]
    ping_count = config["ping_count"]
    runs = config["runs"]
    port = config["iperf3_port"]

    if not isinstance(duration, int) or not 1 <= duration <= 3600:
        raise ValueError("duration_seconds must be between 1 and 3600")

    if not isinstance(interval, int) or not 1 <= interval <= duration:
        raise ValueError("interval_seconds must be between 1 and duration_seconds")

    if not isinstance(parallel, int) or not 1 <= parallel <= 16:
        raise ValueError("parallel_streams must be between 1 and 16")

    if not isinstance(ping_count, int) or not 1 <= ping_count <= 100:
        raise ValueError("ping_count must be between 1 and 100")

    if not isinstance(runs, int) or not 1 <= runs <= 20:
        raise ValueError("runs must be between 1 and 20")

    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("iperf3_port must be between 1 and 65535")

    return config


def analyze_latency_quality(latency):
    """
    Interpret measured latency and packet loss using project-defined
    observation thresholds. This is not a network security verdict.
    """
    packet_loss = latency.get("packet_loss_percent")
    average = latency.get("average_ms")
    jitter = latency.get("jitter_ms")
    received = latency.get("packets_received", 0)
    transmitted = latency.get("packets_transmitted", 0)

    observations = []

    if received == 0:
        latency_status = "NO_RESPONSE"
        observations.append("No successful ICMP responses were received.")

    elif packet_loss is None:
        latency_status = "INCOMPLETE"
        observations.append("Packet-loss information is unavailable.")

    elif packet_loss >= 5:
        latency_status = "HIGH_PACKET_LOSS"
        observations.append(
            "Packet loss is at least 5%; investigate the network path."
        )

    elif packet_loss > 1:
        latency_status = "MODERATE_PACKET_LOSS"
        observations.append(
            "Packet loss is above 1%; repeat the experiment."
        )

    else:
        latency_status = "LOW_PACKET_LOSS"
        observations.append(
            "Observed packet loss is at or below 1%."
        )

    if average is not None:
        if average >= 100:
            observations.append(
                "Average ICMP round-trip latency is at least 100 ms."
            )
        else:
            observations.append(
                "Average ICMP round-trip latency is below 100 ms."
            )

    if jitter is not None:
        if jitter >= 20:
            observations.append(
                "Consecutive RTT variation is at least 20 ms."
            )
        else:
            observations.append(
                "Consecutive RTT variation is below 20 ms."
            )

    return {
        "status": latency_status,
        "packets_transmitted": transmitted,
        "packets_received": received,
        "packet_loss_percent": packet_loss,
        "average_latency_ms": average,
        "mean_absolute_rtt_variation_ms": jitter,
        "observations": observations,
        "assessment_type": "heuristic_observation"
    }



def collect_benchmark_environment():
    """Collect system metadata for benchmark reproducibility."""

    import platform
    import socket

    def command_version(command):
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=5,
                check=False
            )
            return (
                result.stdout or result.stderr
            ).strip().splitlines()[0]
        except (OSError, subprocess.TimeoutExpired, IndexError):
            return None

    cpu_model = None
    memory_total_kb = None

    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass

    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                memory_total_kb = int(line.split()[1])
                break
    except (OSError, ValueError, IndexError):
        pass

    try:
        interfaces = sorted(
            item.name for item in Path("/sys/class/net").iterdir()
        )
    except OSError:
        interfaces = []

    return {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "system": platform.system(),
        "kernel_release": platform.release(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_model": cpu_model,
        "cpu_count": __import__("os").cpu_count(),
        "memory_total_kb": memory_total_kb,
        "network_interfaces": interfaces,
        "iperf3_version": command_version(["iperf3", "--version"]),
        "ping_version": command_version(["ping", "-V"])
    }



# Backward-compatible comparison result aliases.
_compare_benchmark_reports_impl = compare_benchmark_reports

def compare_benchmark_reports(first_file, second_file):
    result = _compare_benchmark_reports_impl(first_file, second_file)
    changes = result.get("changes", {})

    result.setdefault(
        "throughput_change_percent",
        changes.get("throughput_percentage")
    )
    result.setdefault(
        "latency_change_percent",
        changes.get("latency_percentage")
    )
    result.setdefault(
        "packet_loss_change_percent",
        changes.get("packet_loss_percentage")
    )
    result.setdefault(
        "throughput_improved",
        changes.get("throughput_improved")
    )
    result.setdefault(
        "latency_improved",
        changes.get("latency_improved")
    )
    return result
