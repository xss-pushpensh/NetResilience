# Research Methodology

## Objective

NetResilience supports repeatable observation of Linux TCP/IP posture, protocol behavior, throughput, latency, retransmissions and controlled resilience under explicitly configured test conditions.

## Experimental design

1. State a research question and one primary independent variable.
2. Record host/VM, kernel, CPU, memory, network topology, interface, MTU, route, congestion-control algorithm, tool versions and relevant configuration.
3. Establish a baseline using the same endpoints, duration, parallel streams and sampling interval as the impaired or comparison run.
4. Change one factor at a time (for example delay or loss). Avoid simultaneous uncontrolled changes.
5. Repeat runs. Preserve raw output and record failed runs rather than silently discarding them.
6. Analyze each source report independently. Do not average measurements from different algorithms, hosts, configurations or experimental conditions without an explicit justified grouping.
7. Publish sample count, mean, median, standard deviation, range, environment and limitations.

## Measurement interpretation

- Throughput sent and received are distinct measurements.
- Baseline and impaired throughput/latency must remain distinct.
- Average, minimum and maximum latency are not interchangeable.
- Packet loss, retransmissions and jitter depend on the tool and measurement layer.
- A packet-capture handshake classification is evidence from captured packets, not proof of endpoint state.
- A loopback result measures the local software path, not a physical network link.

## Phase 7 traffic impairment safety

The resilience experiment uses Linux tc netem on egress traffic of the selected interface. The code refuses to replace an explicitly configured root qdisc and only removes a root qdisc when it identifies NetEm. Use a dedicated disposable test interface. Never test on a production/default-route/remote-management interface. Inspect qdisc state before and after the run. If cleanup reports an error, stop further experiments and restore the interface.

## Reproducibility record

For each experiment preserve:
- UTC timestamp and project revision.
- Host/kernel and topology.
- Interface and qdisc state before/after.
- Exact command/configuration.
- Baseline and impaired raw reports.
- Number of runs and any excluded/failed run with reason.
- Generated analysis and known limitations.

## Statistical cautions

Descriptive statistics do not establish statistical significance or causality. Avoid claims that a setting caused an effect unless the experiment design controls confounders and has adequate repeated measurements. Report uncertainty and environmental artifacts, especially in virtualized environments.
