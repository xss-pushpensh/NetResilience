# Phase 8 – TCP Congestion Control Research

## Objective
Compare Linux TCP congestion-control algorithms using repeated
throughput, latency and retransmission measurements.

## Method
The iperf3 client uses its per-socket congestion-control option:
-C cubic or -C reno.

This selects the algorithm for the benchmark client's TCP socket.
It does not change the host-wide TCP congestion-control setting.

## Measurements
- iperf3 received throughput
- Ping average, minimum and maximum RTT
- Sender retransmission observations
- Packet-loss observations when available

## Safety
No global sysctl setting is modified by this experiment.

## Limitations
Results depend on kernel, network, server capacity, test order and
virtualization. The server-side algorithm is not changed. Short
experiments do not prove universal algorithm superiority.
