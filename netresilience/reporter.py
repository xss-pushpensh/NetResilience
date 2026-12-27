import json
from datetime import datetime, timezone
from pathlib import Path


def save_json_report(findings, filename):
    output = Path(filename)
    output.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "project": "NetResilience",
        "report_type": "TCP Security Configuration Audit",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_checks": len(findings),
        "summary": {
            status: sum(item["status"] == status for item in findings)
            for status in ("PASS", "INFO", "REVIEW", "UNKNOWN")
        },
        "findings": findings
    }

    output.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    return output


def save_pcap_report(analysis, filename):
    """Save TCP PCAP analysis as a structured JSON report."""

    output = Path(filename)
    output.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "project": "NetResilience",
        "report_type": "TCP PCAP Protocol Analysis",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "analysis": analysis
    }

    output.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    return output
