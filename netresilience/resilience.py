"""Controlled TCP resilience experiments using Linux tc netem."""

import argparse
import csv
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from netresilience.benchmark import run_benchmark


def validate_impairment(delay_ms=0, jitter_ms=0, loss_percent=0):
    if delay_ms < 0 or jitter_ms < 0:
        raise ValueError("Delay and jitter cannot be negative.")
    if jitter_ms > delay_ms and delay_ms > 0:
        raise ValueError("Jitter cannot exceed configured delay.")
    if not 0 <= loss_percent <= 100:
        raise ValueError("Packet loss must be between 0 and 100 percent.")
    if delay_ms == 0 and jitter_ms > 0:
        raise ValueError("Jitter requires a non-zero delay.")
    if delay_ms == 0 and loss_percent == 0:
        raise ValueError("At least one impairment must be configured.")
    return True


def get_default_route_interface():
    result = subprocess.run(
        ["ip", "-o", "route", "show", "default"],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError("Unable to determine the default route.")

    match = re.search(r"\bdev\s+(\S+)", result.stdout)
    return match.group(1) if match else None


def validate_interface(interface):
    if not interface or interface == "lo":
        raise ValueError("Choose a non-loopback test interface.")

    if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,15}", interface):
        raise ValueError("Invalid network interface name.")

    if not Path("/sys/class/net", interface).exists():
        raise ValueError(f"Network interface not found: {interface}")

    return interface


def build_netem_command(
    interface,
    delay_ms=0,
    jitter_ms=0,
    loss_percent=0,
):
    validate_impairment(delay_ms, jitter_ms, loss_percent)
    validate_interface(interface)

    command = ["tc", "qdisc", "add", "dev", interface, "root", "netem"]

    if delay_ms:
        command.extend(["delay", f"{delay_ms}ms"])
        if jitter_ms:
            command.append(f"{jitter_ms}ms")

    if loss_percent:
        command.extend(["loss", f"{loss_percent}%"])

    return command


def _run_tc(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip() or "Traffic control command failed."
        )

    return result.stdout.strip()


def _root_qdisc(interface):
    """Return the root qdisc line, or None when no root qdisc is reported."""
    output = _run_tc(["tc", "qdisc", "show", "dev", interface])
    for line in output.splitlines():
        if re.search(r"\\broot\\b", line):
            return line.strip()
    return None


def apply_netem(interface, delay_ms=0, jitter_ms=0, loss_percent=0):
    command = build_netem_command(
        interface,
        delay_ms,
        jitter_ms,
        loss_percent,
    )
    existing = _root_qdisc(interface)
    # Replacing an existing root qdisc can silently destroy HTB, fq_codel,
    # mq, or another administrator-managed configuration. Only the implicit
    # noqueue root is accepted; callers must use a dedicated test interface.
    if existing and not re.search(r"^qdisc\\s+noqueue\\s+\\S+\\s+root(?:\\s|$)", existing):
        raise RuntimeError(
            f"Refusing to replace existing root qdisc on {interface}: {existing}"
        )
    _run_tc(command)
    return {
        "interface": interface,
        "command": command,
        "applied": True,
        "previous_root_qdisc": existing,
    }


def remove_netem(interface):
    validate_interface(interface)
    current = _root_qdisc(interface)
    if current is None or not re.search(r"^qdisc\\s+netem\\s+\\S+\\s+root(?:\\s|$)", current):
        raise RuntimeError(
            f"Refusing to delete root qdisc on {interface}: NetEm is not the root qdisc."
        )
    # Deleting is safe here because apply_netem only permits the implicit
    # noqueue root and refuses to replace any configured root qdisc.
    _run_tc(["tc", "qdisc", "del", "dev", interface, "root"])
    return True


def _metric(report, section, key):
    try:
        value = report[section][key]
        return float(value) if value is not None else None
    except (KeyError, TypeError, ValueError):
        return None


def calculate_resilience_metrics(baseline, impaired):
    baseline_throughput = _metric(
        baseline, "throughput", "received_mbps"
    )
    impaired_throughput = _metric(
        impaired, "throughput", "received_mbps"
    )

    baseline_latency = _metric(baseline, "latency", "average_ms")
    impaired_latency = _metric(impaired, "latency", "average_ms")

    def difference(before, after):
        if before is None or after is None:
            return None
        return round(after - before, 4)

    def percentage(before, after):
        if before is None or after is None or before == 0:
            return None
        return round(((after - before) / before) * 100, 4)

    return {
        "throughput_baseline_mbps": baseline_throughput,
        "throughput_impaired_mbps": impaired_throughput,
        "throughput_change_percent": percentage(
            baseline_throughput, impaired_throughput
        ),
        "latency_baseline_ms": baseline_latency,
        "latency_impaired_ms": impaired_latency,
        "latency_change_ms": difference(
            baseline_latency, impaired_latency
        ),
        "latency_change_percent": percentage(
            baseline_latency, impaired_latency
        ),
    }


def save_resilience_report(report, output_dir="results"):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    json_path = directory / f"resilience_{timestamp}.json"
    csv_path = directory / f"resilience_{timestamp}.csv"

    json_path.write_text(json.dumps(report, indent=2))

    with csv_path.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["metric", "value"],
        )
        writer.writeheader()

        for key, value in report.get("analysis", {}).items():
            writer.writerow({"metric": key, "value": value})

    return {"json": str(json_path), "csv": str(csv_path)}


def run_resilience_experiment(
    host,
    interface,
    delay_ms=0,
    jitter_ms=0,
    loss_percent=0,
    port=5201,
    duration=10,
    interval=1,
    parallel=1,
    ping_count=10,
    output_dir="results",
    allow_default_route=False,
):
    validate_impairment(delay_ms, jitter_ms, loss_percent)
    validate_interface(interface)

    default_interface = get_default_route_interface()

    if interface == default_interface and not allow_default_route:
        raise ValueError(
            "This is the default-route interface. Use a dedicated test "
            "interface or explicitly pass --allow-default-route."
        )

    if os.geteuid() != 0:
        raise PermissionError("Run this experiment with root privileges.")

    config = {
        "host": host,
        "interface": interface,
        "delay_ms": delay_ms,
        "jitter_ms": jitter_ms,
        "loss_percent": loss_percent,
        "port": port,
        "duration": duration,
        "interval": interval,
        "parallel": parallel,
        "ping_count": ping_count,
    }

    # Baseline measurement: no netem impairment applied.
    baseline = run_benchmark(
        host=host,
        port=port,
        duration=duration,
        interval=interval,
        parallel=parallel,
        ping_count=ping_count,
    )

    applied = False
    impaired = None
    cleanup_error = None

    try:
        # Set before apply: if tc partially changes state and then errors,
        # finally still checks whether NetEm became the root qdisc.
        applied = True
        apply_netem(
            interface,
            delay_ms=delay_ms,
            jitter_ms=jitter_ms,
            loss_percent=loss_percent,
        )

        impaired = run_benchmark(
            host=host,
            port=port,
            duration=duration,
            interval=interval,
            parallel=parallel,
            ping_count=ping_count,
        )
    finally:
        if applied:
            try:
                remove_netem(interface)
            except Exception as exc:
                cleanup_error = str(exc)

    report = {
        "project": "NetResilience",
        "experiment": "TCP Resilience Experiment",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "methodology": (
            "Client-side egress impairment using Linux tc netem. "
            "The impairment is applied to outgoing traffic on the "
            "selected interface."
        ),
        "configuration": config,
        "baseline": baseline,
        "impaired": impaired,
        "analysis": calculate_resilience_metrics(baseline, impaired)
        if impaired else {},
        "cleanup_success": cleanup_error is None,
        "cleanup_error": cleanup_error,
    }

    paths = save_resilience_report(report, output_dir)
    report["report_files"] = paths

    if cleanup_error:
        raise RuntimeError(
            f"IMPORTANT: Could not remove network impairment: {cleanup_error}. "
            f"Report saved at {paths['json']}. Restore the interface manually."
        )

    return report


def main():
    parser = argparse.ArgumentParser(
        description="NetResilience controlled TCP resilience experiment"
    )

    parser.add_argument("--host", required=True, help="Authorized iperf3 server")
    parser.add_argument("--interface", required=True, help="Test interface")
    parser.add_argument("--delay-ms", type=int, default=0)
    parser.add_argument("--jitter-ms", type=int, default=0)
    parser.add_argument("--loss-percent", type=float, default=0)
    parser.add_argument("--port", type=int, default=5201)
    parser.add_argument("--duration", type=int, default=10)
    parser.add_argument("--interval", type=int, default=1)
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--ping-count", type=int, default=10)
    parser.add_argument("--output-dir", default="results")
    parser.add_argument(
        "--allow-default-route",
        action="store_true",
        help="Allow impairment on the default-route interface",
    )

    args = parser.parse_args()

    try:
        report = run_resilience_experiment(
            host=args.host,
            interface=args.interface,
            delay_ms=args.delay_ms,
            jitter_ms=args.jitter_ms,
            loss_percent=args.loss_percent,
            port=args.port,
            duration=args.duration,
            interval=args.interval,
            parallel=args.parallel,
            ping_count=args.ping_count,
            output_dir=args.output_dir,
            allow_default_route=args.allow_default_route,
        )

        print("\nTCP RESILIENCE EXPERIMENT")
        print("-------------------------")
        for key, value in report["analysis"].items():
            print(f"{key}: {value}")

        print("\nReports:")
        print(report["report_files"]["json"])
        print(report["report_files"]["csv"])

    except Exception as exc:
        parser.exit(1, f"\nExperiment failed: {exc}\n")


if __name__ == "__main__":
    main()
