# TCP Benchmark Experiments

NetResilience measures TCP throughput and network latency using
authorized iperf3 servers and ping measurements.

## Available experiments

- Single-stream TCP baseline
- Multi-stream TCP throughput
- Repeated benchmark runs
- Benchmark report comparison

## Run

Start an iperf3 server on an authorized test machine:

    iperf3 -s

Run from NetResilience:

    netresilience benchmark --host SERVER_IP

Use SERVER_IP as the authorized server address.

Results are saved as benchmark reports. Network measurements
depend on the test environment and should be interpreted accordingly.
