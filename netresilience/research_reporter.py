"""JSON, CSV, HTML and SVG research report generation."""

import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path


def _svg_chart(metrics):
    """Create a lightweight SVG chart without external dependencies."""
    entries = [
        (name, values["mean"], values["unit"])
        for name, values in metrics.items()
        if values.get("mean") is not None
    ]

    width = 760
    row_height = 58
    height = max(130, 65 + len(entries) * row_height)
    maximum = max((abs(value) for _, value, _ in entries), default=1) or 1

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="30" font-size="19" font-family="sans-serif" fill="#222">Mean measured values</text>',
    ]

    for index, (name, value, unit) in enumerate(entries):
        y = 55 + index * row_height
        bar_width = min(430, abs(value) / maximum * 430)
        label = html.escape(name)
        display = html.escape(f"{value:.3f} {unit}")

        parts.extend([
            f'<text x="24" y="{y + 16}" font-size="13" font-family="sans-serif" fill="#222">{label}</text>',
            f'<rect x="220" y="{y}" width="{bar_width:.2f}" height="23" fill="#3977b8"/>',
            f'<text x="660" y="{y + 17}" font-size="12" font-family="sans-serif" fill="#222">{display}</text>',
        ])

    parts.append("</svg>")
    return "\n".join(parts)


def save_research_reports(analysis, output_dir="reports"):
    """Save research analysis as JSON, CSV, HTML and SVG."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base = directory / f"research_analysis_{timestamp}"

    json_path = base.with_suffix(".json")
    csv_path = base.with_suffix(".csv")
    html_path = base.with_suffix(".html")
    svg_path = base.with_suffix(".svg")

    chart = _svg_chart(analysis.get("metrics", {}))
    svg_path.write_text(chart, encoding="utf-8")

    json_path.write_text(
        json.dumps(analysis, indent=4),
        encoding="utf-8",
    )

    fields = ["metric", "count", "mean", "median", "stddev", "min", "max", "unit"]
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for metric, values in analysis.get("metrics", {}).items():
            writer.writerow({"metric": metric, **values})

    metric_rows = []
    for metric, values in analysis.get("metrics", {}).items():
        metric_rows.append(
            "<tr>"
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

    observations = "".join(
        f"<li>{html.escape(str(item))}</li>"
        for item in analysis.get("observations", [])
    )
    limitations = "".join(
        f"<li>{html.escape(str(item))}</li>"
        for item in analysis.get("limitations", [])
    )
    sources = "".join(
        f"<li>{html.escape(str(item))}</li>"
        for item in analysis.get("sources", [])
    )

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NetResilience Research Analysis</title>
<style>
body {{ font-family: sans-serif; max-width: 1050px; margin: 35px auto; padding: 0 18px; color: #222; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 9px; text-align: left; }}
th {{ background: #f1f3f5; }}
img {{ max-width: 100%; }}
</style>
</head>
<body>
<h1>NetResilience — Research Analysis</h1>
<p>Sources analysed: {analysis.get('source_count', 0)}</p>
<h2>Statistical results</h2>
<table>
<thead><tr><th>Metric</th><th>Count</th><th>Mean</th><th>Median</th><th>Std. deviation</th><th>Min</th><th>Max</th><th>Unit</th></tr></thead>
<tbody>{''.join(metric_rows)}</tbody>
</table>
<h2>Mean metric chart</h2>
<img src="{html.escape(svg_path.name)}" alt="Mean metric chart">
<h2>Observations</h2><ul>{observations}</ul>
<h2>Limitations</h2><ul>{limitations}</ul>
<h2>Source reports</h2><ul>{sources}</ul>
</body>
</html>"""

    html_path.write_text(document, encoding="utf-8")

    return {
        "json": str(json_path),
        "csv": str(csv_path),
        "html": str(html_path),
        "svg": str(svg_path),
    }
