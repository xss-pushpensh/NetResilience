# Benchmark Reproducibility

## Requirements

- Linux
- Python environment with NetResilience installed
- iperf3
- ping
- An authorized iperf3 server

## Baseline profile

    configs/benchmarks/baseline.json

## Multi-stream profile

    configs/benchmarks/multi_stream.json

## Research guidelines

1. Use the same client and server machines for comparisons.
2. Keep benchmark duration and stream count consistent.
3. Perform multiple runs.
4. Record system and network conditions.
5. Report packet loss and latency alongside throughput.
6. Treat measured RTT variation as a heuristic, not RFC 3393 jitter.

Do not compare results without documenting configuration differences.
