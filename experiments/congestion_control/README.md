# Congestion Control Experiment

Run from an isolated test client with an authorized iperf3 server:

    netresilience-congestion \
      --host SERVER_IP \
      --algorithms cubic reno \
      --runs 3 \
      --duration 10

The selected algorithm is applied to each iperf3 client TCP socket
using iperf3's -C option.

JSON and CSV reports are saved under results/.
