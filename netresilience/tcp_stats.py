from datetime import datetime, timezone
from pathlib import Path
import time


SELECTED_KEYS = [
    "ActiveOpens",
    "PassiveOpens",
    "AttemptFails",
    "EstabResets",
    "CurrEstab",
    "InSegs",
    "OutSegs",
    "RetransSegs",
    "InErrs",
    "OutRsts"
]


def read_tcp_statistics():
    lines = Path("/proc/net/snmp").read_text().splitlines()

    for index, line in enumerate(lines):
        if line.startswith("Tcp:"):
            headers = line.split()[1:]
            values = lines[index + 1].split()[1:]

            if len(headers) != len(values):
                raise RuntimeError("TCP statistics format mismatch")

            return {
                key: int(value)
                for key, value in zip(headers, values)
            }

    raise RuntimeError("TCP statistics not found")


def collect_tcp_statistics():
    stats = read_tcp_statistics()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "/proc/net/snmp",
        "statistics": {
            key: stats.get(key, 0)
            for key in SELECTED_KEYS
        }
    }


def calculate_delta(before, after):
    """Calculate TCP statistic changes and detect counter resets."""

    delta = {}

    for key in SELECTED_KEYS:
        old = before["statistics"][key]
        new = after["statistics"][key]

        if old is None or new is None:
            delta[key] = None
        elif key == "CurrEstab":
            # Current established connections is a gauge, not a counter.
            delta[key] = new - old
        elif new < old:
            # A cumulative counter decreased: possible reset.
            delta[key] = None
        else:
            delta[key] = new - old

    return delta


def display_tcp_statistics():
    result = collect_tcp_statistics()

    descriptions = {
        "ActiveOpens": "Active TCP connection attempts",
        "PassiveOpens": "Passive TCP connection openings",
        "AttemptFails": "Failed TCP connection attempts",
        "EstabResets": "Established connection resets",
        "CurrEstab": "Currently established connections",
        "InSegs": "TCP segments received",
        "OutSegs": "TCP segments sent",
        "RetransSegs": "TCP segments retransmitted",
        "InErrs": "TCP input errors",
        "OutRsts": "TCP reset segments sent"
    }

    print("\n========== NETRESILIENCE TCP STATISTICS ==========")
    print(f"Timestamp: {result['timestamp']}")
    print(f"Source: {result['source']}\n")

    for key, value in result["statistics"].items():
        print(f"{descriptions[key]}: {value}")

    print("===================================================")


def monitor_tcp_statistics(interval=2, samples=3):
    """Compare consecutive TCP counter snapshots."""

    if interval <= 0 or samples < 2:
        raise ValueError("Interval must be positive and samples must be at least 2")

    previous = collect_tcp_statistics()

    print("\n========== TCP DELTA MONITOR ==========")
    print(f"Interval: {interval} seconds")
    print(f"Samples: {samples}\n")

    for number in range(1, samples):
        time.sleep(interval)

        current = collect_tcp_statistics()
        delta = calculate_delta(previous, current)

        print(f"Measurement {number}")
        print(f"Time: {current['timestamp']}")
        print(f"New active connections: {delta['ActiveOpens']}")
        print(f"New failed attempts: {delta['AttemptFails']}")
        print(f"New retransmissions: {delta['RetransSegs']}")
        print(f"New input errors: {delta['InErrs']}")
        print(f"New TCP resets sent: {delta['OutRsts']}")
        print("-" * 40)

        previous = current

    print("========== MONITOR COMPLETE ==========")


def analyze_tcp_delta(delta):
    """Analyze TCP counter changes and retransmission ratio."""

    sent = delta.get("OutSegs", 0)
    retransmitted = delta.get("RetransSegs", 0)

    if sent is None or retransmitted is None:
        ratio = None
        status = "COUNTER_RESET"
    elif sent == 0:
        ratio = 0.0 if retransmitted == 0 else None
        status = "NO_OUTBOUND_TRAFFIC" if retransmitted == 0 else "INVALID"
    else:
        ratio = (retransmitted / sent) * 100
        status = "MEASURED"

    return {
        "outbound_segments": sent,
        "retransmitted_segments": retransmitted,
        "retransmission_percentage": (
            round(ratio, 4) if ratio is not None else None
        ),
        "measurement_status": status
    }
