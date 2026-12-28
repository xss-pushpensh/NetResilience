"""Command-line interface for research analysis."""

import argparse
import sys

from netresilience.analyzer import load_report_files, analyze_reports
from netresilience.research_reporter import save_research_reports


def main():
    parser = argparse.ArgumentParser(
        description="Analyze NetResilience TCP experiment reports."
    )
    parser.add_argument(
        "reports",
        nargs="+",
        help="JSON report files or directories containing JSON reports.",
    )
    parser.add_argument(
        "--output",
        default="reports/research",
        help="Output directory (default: reports/research).",
    )
    args = parser.parse_args()

    try:
        reports = load_report_files(args.reports)
        analysis = analyze_reports(reports)
        paths = save_research_reports(analysis, args.output)

        print("\nNETRESILIENCE RESEARCH ANALYSIS")
        print("--------------------------------")

        for group in analysis.get("groups", []):
            context = group.get("context", {})
            label = ", ".join(f"{key}={value}" for key, value in context.items())
            print(f"\\nSource: {group['source']} ({label or 'default context'})")
            for metric, values in group.get("metrics", {}).items():
                print(
                    f"  {metric}: mean={values['mean']:.3f} "
                    f"{values['unit']}, samples={values['count']}"
                )

        print("\nObservations:")
        for observation in analysis["observations"]:
            print(f"- {observation}")

        print("\nGenerated reports:")
        for file_type, path in paths.items():
            print(f"{file_type.upper()}: {path}")

    except Exception as exc:
        print(f"Research analysis failed: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
