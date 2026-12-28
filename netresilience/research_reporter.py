"""JSON, CSV, HTML and SVG research report generation."""

import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path


def _group_entries(analysis):
    groups = analysis.get("groups") or [{
        "source": "combined",
        "metrics": analysis.get("metrics", {}),
    }]
    return [
        (
            group.get("source", "unknown")
            + (
                " [" + ", ".join(
                    f"{key}={value}" for key, value in group.get("context", {}).items()
                ) + "]"
                if group.get("context") else ""
            ),
            name,
            values,
        )
        for group in groups
        for name, values in group.get("metrics", {}).items()
    ]


def _svg_chart(analysis):
    """Create an SVG chart with source-qualified metric labels."""
    entries = [
        (f"{Path(source).name}: {name}", values["mean"], values["unit"])
        for source, name, values in _group_entries(analysis)
        if values.get("mean") is not None
    ]
    width, row_height = 900, 58
    height = max(130, 65 + len(entries) * row_height)
    maximum = max((abs(value) for _, value, _ in entries), default=1) or 1
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="30" font-size="19" font-family="sans-serif" fill="#222">Mean measured values by source</text>',
    ]
    for index, (name, value, unit) in enumerate(entries):
        y = 55 + index * row_height
        bar_width = min(470, abs(value) / maximum * 470)
        parts.extend([
            f'<text x="24" y="{y + 16}" font-size="12" font-family="sans-serif" fill="#222">{html.escape(name)}</text>',
            f'<rect x="390" y="{y}" width="{bar_width:.2f}" height="23" fill="#3977b8"/>',
            f'<text x="875" y="{y + 17}" text-anchor="end" font-size="12" font-family="sans-serif" fill="#222">{html.escape(f"{value:.3f} {unit}")}</text>',
        ])
    parts.append("</svg>")
    return "\n".join(parts)


def save_research_reports(analysis, output_dir="reports"):
    """Save grouped research analysis as JSON, CSV, HTML and SVG."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base = directory / f"research_analysis_{timestamp}"
    paths = {
        "json": base.with_suffix(".json"),
        "csv": base.with_suffix(".csv"),
        "html": base.with_suffix(".html"),
        "svg": base.with_suffix(".svg"),
    }
    paths["json"].write_text(json.dumps(analysis, indent=4), encoding="utf-8")
    paths["svg"].write_text(_svg_chart(analysis), encoding="utf-8")

    fields = ["source", "metric", "count", "mean", "median", "stddev", "min", "max", "unit"]
    with paths["csv"].open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for source, metric, values in _group_entries(analysis):
            writer.writerow({"source": source, "metric": metric, **values})

    rows = []
    for source, metric, values in _group_entries(analysis):
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(source))}</td>"
            f"<td>{html.escape(metric)}</td>"
            f"<td>{values.get('count', 0)}</td>"
            f"<td>{values.get('mean')}</td>"
            f"<td>{values.get('median')}</td>"
            f"<td>{values.get('stddev')}</td>"
            f"<td>{values.get('min')}</td>"
            f"<td>{values.get('max')}</td>"
            f"<td>{html.escape(str(values.get('unit', '')))}</td>"
            "</tr>"
        )
    observations = "".join(f"<li>{html.escape(str(x))}</li>" for x in analysis.get("observations", []))
    limitations = "".join(f"<li>{html.escape(str(x))}</li>" for x in analysis.get("limitations", []))
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NetResilience Research Analysis</title>
<style>
body {{ font-family: sans-serif; max-width: 1100px; margin: 35px auto; padding: 0 18px; color: #222; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 9px; text-align: left; }}
th {{ background: #f1f3f5; }} img {{ max-width: 100%; }}
</style></head><body>
<h1>NetResilience — Research Analysis</h1>
<p>Sources analysed independently: {analysis.get('source_count', 0)}</p>
<h2>Measurements by source</h2>
<table><thead><tr><th>Source</th><th>Metric</th><th>Count</th><th>Mean</th><th>Median</th><th>Std. deviation</th><th>Min</th><th>Max</th><th>Unit</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>Mean metric chart</h2><img src="{html.escape(paths['svg'].name)}" alt="Mean metric chart">
<h2>Observations</h2><ul>{observations}</ul>
<h2>Limitations</h2><ul>{limitations}</ul>
</body></html>"""
    paths["html"].write_text(document, encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}
