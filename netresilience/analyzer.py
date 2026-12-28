"""Research analysis that preserves measurement meaning and source groups."""

import json
import math
import statistics
from pathlib import Path

# Keep unlike measurements separate. In particular, sent/received throughput,
# baseline/impaired values, and average/min/max latency are not interchangeable.
METRIC_ALIASES = {
    "received_mbps": "received_throughput_mbps",
    "sent_mbps": "sent_throughput_mbps",
    "throughput_mbps": "throughput_mbps",
    "throughput_baseline_mbps": "baseline_throughput_mbps",
    "throughput_impaired_mbps": "impaired_throughput_mbps",
    "average_ms": "average_latency_ms",
    "avg_ms": "average_latency_ms",
    "latency_avg_ms": "average_latency_ms",
    "min_ms": "minimum_latency_ms",
    "max_ms": "maximum_latency_ms",
    "latency_min_ms": "minimum_latency_ms",
    "latency_max_ms": "maximum_latency_ms",
    "latency_baseline_ms": "baseline_latency_ms",
    "latency_impaired_ms": "impaired_latency_ms",
    "jitter_ms": "jitter_ms",
    "packet_loss_percent": "packet_loss_percent",
    "loss_percent": "packet_loss_percent",
    "sender_retransmissions": "sender_retransmissions",
    "retransmissions": "retransmissions",
}

METRIC_UNITS = {
    "received_throughput_mbps": "Mbps",
    "sent_throughput_mbps": "Mbps",
    "throughput_mbps": "Mbps",
    "baseline_throughput_mbps": "Mbps",
    "impaired_throughput_mbps": "Mbps",
    "average_latency_ms": "ms",
    "minimum_latency_ms": "ms",
    "maximum_latency_ms": "ms",
    "baseline_latency_ms": "ms",
    "impaired_latency_ms": "ms",
    "jitter_ms": "ms",
    "packet_loss_percent": "%",
    "sender_retransmissions": "count",
    "retransmissions": "count",
}


def _walk_metrics(data):
    """Yield recognized finite measurements without traversing summary objects."""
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
        if isinstance(content, (dict, list)):
            reports.append({"file": str(path), "content": content})
    if not reports:
        raise ValueError("No valid JSON reports were found.")
    return reports


def summarize_values(values):
    """Calculate descriptive statistics for numeric measurements."""
    if not values:
        return {"count": 0, "mean": None, "median": None, "stddev": None, "min": None, "max": None}
    return {
        "count": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "stddev": statistics.stdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def _summarize_report(content):
    """Return independent groups for each algorithm/result in a report."""
    result_items = content.get("results") if isinstance(content, dict) else None
    if isinstance(result_items, list) and result_items:
        candidates = result_items
    else:
        candidates = [content]

    groups = []
    for candidate in candidates:
        collected = {name: [] for name in METRIC_UNITS}
        for metric, value in _walk_metrics(candidate):
            collected[metric].append(value)
        metrics = {
            name: {**summarize_values(values), "unit": METRIC_UNITS[name]}
            for name, values in collected.items()
            if values
        }
        context = {}
        if isinstance(candidate, dict):
            for field in ("algorithm", "congestion_control", "host", "interface"):
                if candidate.get(field) is not None:
                    context[field] = str(candidate[field])
            if isinstance(candidate.get("configuration"), dict):
                context["configuration"] = json.dumps(
                    candidate["configuration"], sort_keys=True, separators=(",", ":")
                )
        groups.append({"context": context, "metrics": metrics})
    return groups


def analyze_reports(reports):
    """Summarize each source independently; never pool across report files."""
    groups = []
    for report in reports:
        metrics = _summarize_report(report["content"])
        groups.append({
            "source": report["file"],
            "metrics": metrics,
        })

    # Backward-compatible top-level metrics are provided only for a single
    # source. Multi-source analyses must consume groups to avoid false pooling.
    metrics = groups[0]["metrics"] if len(groups) == 1 else {}
    observations = []
    if len(groups) > 1:
        observations.append(
            "Multiple source reports were kept separate; compare matching experiment conditions manually."
        )
    for group in groups:
        for metric, values in group["metrics"].items():
            observations.append(
                f"{Path(group['source']).name} — {metric}: mean {values['mean']:.3f} "
                f"{values['unit']} across {values['count']} measurement(s)."
            )
    if not observations:
        observations.append("No recognized TCP performance metrics were found in the supplied reports.")

    return {
        "project": "NetResilience",
        "report_type": "TCP Research Analysis",
        "source_count": len(reports),
        "sources": [report["file"] for report in reports],
        "metrics": metrics,
        "groups": groups,
        "observations": observations,
        "limitations": [
            "Statistics are calculated independently per source report; multiple files are never pooled.",
            "Within one report, repeated run measurements are summarized together unless the source report separates them.",
            "Different algorithms or configurations inside one source are not automatically treated as comparable; inspect the source structure before interpretation.",
            "Standard deviation describes variation and does not establish statistical significance.",
            "Latency and jitter definitions depend on the original measurement tool.",
            "The analyzer does not establish causation or universal network performance conclusions.",
        ],
    }
