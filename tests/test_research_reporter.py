import json

from netresilience.research_reporter import save_research_reports


def test_research_report_files_are_created(tmp_path):
    analysis = {
        "project": "NetResilience",
        "source_count": 1,
        "sources": ["sample.json"],
        "metrics": {
            "throughput_mbps": {
                "count": 2,
                "mean": 100.0,
                "median": 100.0,
                "stddev": 10.0,
                "min": 90.0,
                "max": 110.0,
                "unit": "Mbps",
            }
        },
        "observations": ["Sample observation"],
        "limitations": ["Sample limitation"],
    }

    paths = save_research_reports(analysis, tmp_path)

    for path in paths.values():
        assert path.endswith((".json", ".csv", ".html", ".svg"))
        assert __import__("pathlib").Path(path).is_file()

    saved = json.loads(
        __import__("pathlib").Path(paths["json"]).read_text()
    )
    assert saved["source_count"] == 1

    html_report = __import__("pathlib").Path(paths["html"]).read_text()
    assert "NetResilience" in html_report
    assert "Sample observation" in html_report
