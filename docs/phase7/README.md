# Phase 7 — TCP Resilience Experiments

## Research objective

Measure TCP performance changes under controlled network impairments.

## Experiment types

- Packet loss
- Network delay
- Delay variation (jitter)
- Combined delay, jitter and packet loss

## Methodology

1. Measure baseline TCP throughput and latency.
2. Apply an impairment using Linux `tc netem`.
3. Measure throughput and latency again.
4. Remove the impairment.
5. Compare baseline and impaired measurements.
6. Save JSON and CSV research reports.

## Important limitations

- Impairment is applied to client-side outgoing traffic only.
- Results depend on server load, route, congestion and system conditions.
- Repeat experiments before drawing conclusions.
- RTT variation is not necessarily RFC 3393 IP packet delay variation.
- This phase measures impaired performance; it does not yet implement
  a dedicated recovery-over-time experiment.

## Safety

Use an authorized iperf3 server and a dedicated test interface.
The default-route interface is protected unless explicitly allowed.
The experiment attempts to remove the netem root qdisc after measurement.
If cleanup fails, restore the interface before continuing.
