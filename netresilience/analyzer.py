"""Research analysis for NetResilience experiment reports."""

import json
import math
import statistics
from pathlib import Path

METRIC_ALIASES = {
    "received_mbps": "throughput_mbps",
    "sent_mbps": "throughput_mbps",
    "throughput_mbps": "throughput_mbps",
    "throughput_baseline_mbps": "throughput_mbps",
    "throughput_impaired_mbps": "throughput_mbps",
    "average_ms": "latency_ms",
    "avg_ms": "latency_ms",
    "latency_avg_ms": "latency_ms",
    "latency_min_ms": "latency_ms",
    "latency_max_ms": "latency_ms",
    "latency_baseline_ms": "latency_ms",
    "latency_impaired_ms": "latency_ms",
    "jitter_ms": "jitter_ms",
    "packet_loss_percent": "packet_loss_percent",
    "loss_percent": "packet_loss_percent",
    "sender_retransmissions": "retransmissions",
    "retransmissions": "retransmissions",
}

METRIC_UNITS = {
    "throughput_mbps": "Mbps",
    "latency_ms": "ms",
    "jitter_ms": "ms",
    "packet_loss_percent": "%",
    "retransmissions": "count",
}


def _walk_metrics(data):
    """Yield recognized numeric measurements from nested report data."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "summary":
                continue

            normalized = METRIC_ALIASES.get(key)

            if normalized and isinstance(value, (int, float)) and not isinstance(value, bool):
                if math.isfinite(value):
                    yield normalized, float(value)

            elif isinstance(value, (dict, list)):
                yield from _walk_metrics(value)

    elif isinstance(data, list):
        for item in data:
            yield from _walk_metrics(item)


def load_report_files(paths):
    """Load JSON reports from files or directories."""
    files = []

    for item in paths:
        path = Path(item).expanduser()

        if path.is_dir():
            files.extend(sorted(path.rglob("*.json")))
        elif path.is_file() and path.suffix.lower() == ".json":
            files.append(path)
        else:
            raise FileNotFoundError(f"Report path not found or not JSON: {path}")

    unique_files = list(dict.fromkeys(files))
    if not unique_files:
        raise ValueError("No JSON report files were found.")

    reports = []
    for path in unique_files:
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise ValueError(f"Unable to read report {path}: {exc}") from exc

        if not isinstance(content, (dict, list)):
            continue

        reports.append({"file": str(path), "content": content})

    if not reports:
        raise ValueError("No valid JSON reports were found.")

    return reports


def summarize_values(values):
    """Calculate descriptive statistics for numeric measurements."""
    if not values:
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "stddev": None,
            "min": None,
            "max": None,
        }

    return {
        "count": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "stddev": statistics.stdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def analyze_reports(reports):
    """Analyze measurements extracted from loaded reports."""
    collected = {name: [] for name in METRIC_UNITS}

    for report in reports:
        for metric, value in _walk_metrics(report["content"]):
            collected[metric].append(value)

    metrics = {
        name: {
            **summarize_values(values),
            "unit": METRIC_UNITS[name],
        }
        for name, values in collected.items()
        if values
    }

    observations = []
    if "throughput_mbps" in metrics:
        item = metrics["throughput_mbps"]
        observations.append(
            f"Throughput: mean {item['mean']:.3f} Mbps across {item['count']} measurement(s)."
        )

    if "latency_ms" in metrics:
        item = metrics["latency_ms"]
        observations.append(
            f"Latency: mean {item['mean']:.3f} ms across {item['count']} measurement(s)."
        )

    if "packet_loss_percent" in metrics:
        item = metrics["packet_loss_percent"]
        observations.append(
            f"Packet loss: mean {item['mean']:.3f}% across {item['count']} measurement(s)."
        )

    if "retransmissions" in metrics:
        item = metrics["retransmissions"]
        observations.append(
            f"Retransmissions: mean {item['mean']:.3f} across {item['count']} measurement(s)."
        )

    if not observations:
        observations.append(
            "No recognized TCP performance metrics were found in the supplied reports."
        )

    return {
        "project": "NetResilience",
        "report_type": "TCP Research Analysis",
        "source_count": len(reports),
        "sources": [report["file"] for report in reports],
        "metrics": metrics,
        "observations": observations,
        "limitations": [
            "Statistics describe only the supplied measurements.",
            "Measurements from different hosts, configurations or environments may not be directly comparable.",
            "Standard deviation describes variation; it does not establish statistical significance.",
            "Repeated values from summary and raw sections are not intentionally combined from summary objects.",
            "The analyzer does not establish causation or universal network performance conclusions.",
            "Latency and jitter definitions depend on the original measurement tool.",
        ],
    }
