import argparse

from netresilience.config_auditor import (
    audit_tcp_configuration,
    display_audit
)
from netresilience.interface_auditor import display_interface_audit
from netresilience.reporter import save_json_report, save_pcap_report
from netresilience.tcp_stats import display_tcp_statistics, monitor_tcp_statistics
from netresilience.protocol_analyzer import analyze_pcap, display_pcap_analysis
from netresilience.benchmark import run_benchmark, display_benchmark, save_benchmark_report
from netresilience.benchmark import run_repeated_benchmark, save_repeated_benchmark_report, summarize_repeated_benchmark, compare_benchmark_reports, save_comparison_report, display_comparison


def main():
    parser = argparse.ArgumentParser(
        prog="netresilience",
        description="Linux TCP/IP Security, Resilience and Performance Research Platform"
    )

    parser.add_argument(
        "--version",
        action="version",
        version="NetResilience 0.1.0"
    )

    subparsers = parser.add_subparsers(dest="command")

    audit_parser = subparsers.add_parser(
        "audit",
        help="Audit global TCP/IP security configuration"
    )

    audit_parser.add_argument(
        "--json",
        action="store_true",
        help="Save audit results as a JSON report"
    )

    stats_parser = subparsers.add_parser(
        "stats",
        help="Display Linux TCP kernel statistics"
    )

    stats_parser.add_argument(
        "--monitor",
        action="store_true",
        help="Measure TCP counter changes over time"
    )

    stats_parser.add_argument(
        "--interval",
        type=float,
        default=2,
        help="Seconds between measurements"
    )

    stats_parser.add_argument(
        "--samples",
        type=int,
        default=3,
        help="Number of snapshots to collect"
    )

    subparsers.add_parser(
        "interfaces",
        help="Audit individual network interface settings"
    )

    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Analyze TCP traffic from a PCAP capture"
    )

    analyze_parser.add_argument(
        "pcap_file",
        help="Path to the PCAP or PCAPNG file"
    )

    analyze_parser.add_argument(
        "--json",
        nargs="?",
        const="results/tcp_pcap_analysis.json",
        metavar="FILE",
        help="Save analysis as JSON (default: results/tcp_pcap_analysis.json)"
    )

    benchmark_parser = subparsers.add_parser(
        "benchmark",
        help="Run TCP throughput and latency benchmarks"
    )
    benchmark_parser.add_argument("--host", required=True, help="Authorized iperf3 server hostname or IP")
    benchmark_parser.add_argument("--port", type=int, default=5201)
    benchmark_parser.add_argument("--duration", type=int, default=10)
    benchmark_parser.add_argument("--interval", type=int, default=1)
    benchmark_parser.add_argument("--parallel", type=int, default=1)
    benchmark_parser.add_argument("--ping-count", type=int, default=10)
    benchmark_parser.add_argument("--output-dir", default="results")
    benchmark_parser.add_argument("--config", help="Load benchmark settings from a JSON profile")


    repeat_parser = subparsers.add_parser(
        "benchmark-repeat",
        help="Run repeated TCP performance experiments"
    )
    repeat_parser.add_argument("--host", required=True)
    repeat_parser.add_argument("--port", type=int, default=5201)
    repeat_parser.add_argument("--duration", type=int, default=10)
    repeat_parser.add_argument("--interval", type=int, default=1)
    repeat_parser.add_argument("--parallel", type=int, default=1)
    repeat_parser.add_argument("--ping-count", type=int, default=10)
    repeat_parser.add_argument("--runs", type=int, default=3)
    repeat_parser.add_argument("--output-dir", default="results")
    repeat_parser.add_argument("--config", help="Load repeated benchmark settings from a JSON profile")

    compare_parser = subparsers.add_parser(
        "benchmark-compare",
        help="Compare two saved TCP benchmark JSON reports"
    )
    compare_parser.add_argument("baseline")
    compare_parser.add_argument("comparison")
    compare_parser.add_argument("--output-dir", default="results")

    args = parser.parse_args()

    if args.command == "benchmark-repeat":
        try:
            if args.config:
                from netresilience.benchmark import load_benchmark_config

                config = load_benchmark_config(args.config)
                args.port = config["iperf3_port"]
                args.duration = config["duration_seconds"]
                args.interval = config["interval_seconds"]
                args.parallel = config["parallel_streams"]
                args.ping_count = config["ping_count"]
                args.runs = config["runs"]

            experiment = run_repeated_benchmark(
                host=args.host,
                runs=args.runs,
                port=args.port,
                duration=args.duration,
                interval=args.interval,
                parallel=args.parallel,
                ping_count=args.ping_count
            )

            summary = summarize_repeated_benchmark(experiment)

            print("\n========== REPEATED EXPERIMENT SUMMARY ==========")
            import json
            print(json.dumps(summary, indent=4))

            json_path, csv_path = save_repeated_benchmark_report(
                experiment,
                args.output_dir
            )

            print(f"\nJSON report: {json_path}")
            print(f"CSV report : {csv_path}")
            return

        except (FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
            parser.error(str(exc))

    if args.command == "benchmark-compare":
        comparison = compare_benchmark_reports(
            args.baseline,
            args.comparison
        )

        display_comparison(comparison)

        json_path, csv_path = save_comparison_report(
            comparison,
            args.output_dir
        )

        print(f"\nJSON report: {json_path}")
        print(f"CSV report : {csv_path}")
        return


    if args.command == "benchmark":
        try:
            if args.config:
                from netresilience.benchmark import load_benchmark_config

                config = load_benchmark_config(args.config)
                args.port = config["iperf3_port"]
                args.duration = config["duration_seconds"]
                args.interval = config["interval_seconds"]
                args.parallel = config["parallel_streams"]
                args.ping_count = config["ping_count"]

            result = run_benchmark(
                host=args.host,
                port=args.port,
                duration=args.duration,
                interval=args.interval,
                parallel=args.parallel,
                ping_count=args.ping_count
            )
            display_benchmark(result)
            json_path, csv_path = save_benchmark_report(
                result,
                args.output_dir
            )
            print(f"\nJSON report saved: {json_path}")
            print(f"CSV report saved : {csv_path}")
        except (FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
            parser.error(str(exc))
        return

    if args.command == "audit":
        display_audit()

        if args.json:
            findings = audit_tcp_configuration()
            path = save_json_report(
                findings,
                "results/tcp_security_audit.json"
            )
            print(f"\nJSON report saved: {path}")

    elif args.command == "stats":
        if args.monitor:
            monitor_tcp_statistics(args.interval, args.samples)
        else:
            display_tcp_statistics()

    elif args.command == "interfaces":
        display_interface_audit()

    elif args.command == "analyze":
        try:
            result = analyze_pcap(args.pcap_file)
            display_pcap_analysis(result)

            if args.json:
                report_path = save_pcap_report(result, args.json)
                print(f"\nJSON report saved: {report_path}")
        except (FileNotFoundError, OSError, ValueError) as exc:
            parser.error(str(exc))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
