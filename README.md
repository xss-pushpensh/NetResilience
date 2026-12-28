# NetResilience

**Linux TCP/IP Security, Resilience and Performance Research Platform**

NetResilience is a Linux-focused research toolkit for inspecting TCP/IP security posture, collecting kernel TCP statistics, analyzing packet captures, measuring TCP performance, running controlled resilience experiments, and producing research reports.

> Research and lab use only. Run active network experiments only on systems and interfaces you own or are explicitly authorized to test.

## Capabilities

- TCP/IP security posture and interface configuration audits.
- Linux TCP statistics from kernel counters.
- IPv4/IPv6 TCP packet-capture analysis using Scapy.
- TCP throughput and latency benchmarking using iperf3 and ping.
- Controlled tc netem resilience experiments with safeguards against replacing existing root qdiscs.
- Congestion-control benchmarking using per-socket selection where supported; global sysctl settings are not changed.
- JSON, CSV, HTML and SVG research reporting with source-separated metric summaries.

## Requirements

- Linux (Kali Linux, Debian or Ubuntu recommended).
- Python 3.10 or newer.
- iproute2 (ip, tc), iputils-ping, iperf3, and optionally tcpdump.
- Root privileges are required only for operations that need privileged network access, such as selected tc experiments.

Install system tools on Debian/Kali/Ubuntu:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip iproute2 iputils-ping iperf3 tcpdump
```

## Installation

```bash
git clone https://github.com/xss-pushpensh/NetResilience.git
cd NetResilience
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Quick start

Show available commands:

```bash
netresilience --help
netresilience-research --help
netresilience-congestion --help
netresilience-resilience --help
```

Collect TCP statistics:

```bash
netresilience stats
```

Analyze an authorized packet capture:

```bash
netresilience analyze path/to/capture.pcap
```

Run tests:

```bash
python -m pytest -v
python -m pip check
```

Use each command's --help output as the authoritative interface for its current arguments.

## Research workflow

1. Record the host, kernel, interface, tool versions and test topology.
2. Collect a baseline using the same endpoint, duration and traffic parameters intended for the experiment.
3. Change one experimental variable at a time.
4. Repeat runs and preserve raw JSON reports.
5. Analyze reports while retaining source separation and metric meaning.
6. Report environment, sample count, variation, limitations and any failed/partial runs.

See [Research Methodology](docs/RESEARCH_METHODOLOGY.md), [Installation](docs/INSTALLATION.md), [Testing](docs/TESTING.md), and [Release Checklist](docs/RELEASE_CHECKLIST.md).

## Safety notes

- Do not run traffic impairment against a production, shared, default-route or remote-management interface.
- Phase 7 refuses to replace an explicitly configured root qdisc. Use a dedicated disposable test interface with an understood initial qdisc state.
- Verify interface and qdisc state before and after every privileged experiment.
- A cleanup failure can leave traffic impairment active. Treat cleanup errors as urgent and restore the interface before continuing.
- Never change global congestion-control sysctls for a benchmark; per-socket selection is preferred.
- Packet captures and reports can contain sensitive addresses and traffic metadata. Sanitize before publishing.

## Scientific limitations

- Loopback and virtual-machine measurements are not representative of physical network performance.
- Packet-capture handshake labels describe observed packet evidence, not a complete proof of TCP endpoint state.
- Retransmission and jitter calculations are tool-specific estimates; consult the methodology document.
- Descriptive statistics do not establish statistical significance or causality.
- Compare measurements only when topology, host, algorithm, configuration and measurement method are compatible.

## Project status

The repository contains the ten planned implementation phases. Earlier local test runs were reported during development; always run the current checkout's test suite before relying on a release. Current GitHub source changes should be treated as unverified until CI or a clean local test run confirms them.

## License

MIT. See [LICENSE](LICENSE).
