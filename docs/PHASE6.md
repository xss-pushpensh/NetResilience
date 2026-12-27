# Phase 6 - TCP Performance Benchmarking


## Final Research and Comparison Improvements

The benchmarking comparison engine supports:

- Single-run and repeated-run report comparisons.
- Throughput, latency and packet-loss comparison.
- Missing latency observations when ping packets are lost.
- Safe handling of zero-baseline percentage calculations.
- Configuration compatibility warnings.
- JSON and CSV comparison exports.
- Dedicated offline tests for comparison edge cases.

### Configuration compatibility

The comparison engine checks available metadata such as:

- Destination host
- iperf3 port
- Test duration
- Parallel TCP streams

A mismatch produces a warning. Missing metadata is reported as incomplete.

Matching these fields does not prove identical experimental conditions.

### Measurement limitations

- Throughput is measured using iperf3.
- Latency is measured using ICMP ping.
- Reported jitter is mean absolute variation between consecutive RTT samples.
- This jitter value is not an RFC 3393 IP packet delay variation measurement.
- ICMP packet loss is not equivalent to TCP data-segment loss.
- TCP retransmission metrics depend on the iperf3 version and output format.
- Sequential experiments may be affected by CPU load and network changes.
- Comparisons should use the same machines, network path, kernel and congestion-control settings wherever possible.

### Verification status

Implementation updates are pending full local verification.

Do not describe Phase 6 as verified until its tests and controlled benchmark experiments have completed successfully.
