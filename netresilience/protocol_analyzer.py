from collections import Counter
from pathlib import Path

from scapy.all import IP, IPv6, TCP, PcapReader


def _endpoint(ip, port):
    if ":" in ip:
        return f"[{ip}]:{port}"
    return f"{ip}:{port}"


def _get_ip_pair(packet):
    if IP in packet:
        return packet[IP].src, packet[IP].dst

    if IPv6 in packet:
        return packet[IPv6].src, packet[IPv6].dst

    return None, None


def analyze_pcap(pcap_file):
    """Analyze TCP packet behavior from an offline PCAP capture."""

    path = Path(pcap_file)

    if not path.is_file():
        raise FileNotFoundError(f"PCAP file not found: {path}")

    flags_count = Counter()
    flows = {}

    total_packets = 0
    tcp_packets = 0
    non_tcp_packets = 0
    possible_retransmissions = 0
    duplicate_syn_packets = 0

    with PcapReader(str(path)) as capture:
        for packet in capture:
            total_packets += 1

            if TCP not in packet:
                non_tcp_packets += 1
                continue

            src_ip, dst_ip = _get_ip_pair(packet)

            if src_ip is None:
                continue

            tcp_packets += 1
            tcp = packet[TCP]

            src = (src_ip, int(tcp.sport))
            dst = (dst_ip, int(tcp.dport))

            flow_key = tuple(sorted((src, dst)))
            direction = (src, dst)

            flow = flows.setdefault(flow_key, {
                "endpoints": [
                    _endpoint(*flow_key[0]),
                    _endpoint(*flow_key[1])
                ],
                "packets": 0,
                "syn_sources": set(),
                "synack_sources": set(),
                "ack_sources": set(),
                "syn_count": 0,
                "duplicate_syn_count": 0,
                "fin_packets": 0,
                "rst_packets": 0,
                "repeated_segments": 0,
                "segment_signatures": set(),
                "first_syn_source": None,
                "first_syn_destination": None,
                "handshake_completed": False,
            })

            flow["packets"] += 1

            flags = int(tcp.flags)

            syn = bool(flags & 0x02)
            ack = bool(flags & 0x10)
            fin = bool(flags & 0x01)
            rst = bool(flags & 0x04)

            payload_length = len(bytes(tcp.payload))

            # TCP flag statistics
            if syn and not ack:
                flags_count["SYN"] += 1
            elif syn and ack:
                flags_count["SYN-ACK"] += 1

            if ack:
                flags_count["ACK"] += 1

            if fin:
                flags_count["FIN"] += 1
                flow["fin_packets"] += 1

            if rst:
                flags_count["RST"] += 1
                flow["rst_packets"] += 1

            # Initial SYN tracking
            if syn and not ack:
                flow["syn_count"] += 1
                flow["syn_sources"].add(src)

                if flow["first_syn_source"] is None:
                    flow["first_syn_source"] = src
                    flow["first_syn_destination"] = dst

                if flow["syn_count"] > 1:
                    flow["duplicate_syn_count"] += 1
                    duplicate_syn_packets += 1

            # SYN-ACK tracking
            if syn and ack:
                flow["synack_sources"].add(src)

            # ACK tracking
            if ack and not syn:
                flow["ack_sources"].add(src)

            # Repeated TCP segment observation
            signature = (
                direction,
                int(tcp.seq),
                int(tcp.ack),
                flags,
                payload_length
            )

            track_segment = payload_length > 0 or syn or fin

            if track_segment:
                if signature in flow["segment_signatures"]:
                    flow["repeated_segments"] += 1
                    possible_retransmissions += 1
                else:
                    flow["segment_signatures"].add(signature)

    flow_results = []

    for flow in flows.values():
        initiator = flow["first_syn_source"]
        responder = None

        if initiator:
            responder = next(
                (
                    endpoint
                    for endpoint in flow["synack_sources"]
                    if endpoint == flow["first_syn_destination"]
                ),
                None
            )

        final_ack = bool(
            initiator
            and responder
            and initiator in flow["ack_sources"]
        )

        if initiator and responder and final_ack:
            handshake_status = "COMPLETE_EVIDENCE"
            flow["handshake_completed"] = True

        elif initiator and responder:
            handshake_status = "INCOMPLETE_EVIDENCE"

        elif initiator:
            handshake_status = "SYN_WITHOUT_SYNACK_EVIDENCE"

        else:
            handshake_status = "INSUFFICIENT_HANDSHAKE_EVIDENCE"

        flow_results.append({
            "endpoints": flow["endpoints"],
            "packets": flow["packets"],
            "handshake_status": handshake_status,
            "syn_count": flow["syn_count"],
            "duplicate_syn_count": flow["duplicate_syn_count"],
            "possible_retransmissions": flow["repeated_segments"],
            "fin_packets": flow["fin_packets"],
            "rst_packets": flow["rst_packets"],
        })

    return {
        "pcap_file": str(path),
        "total_packets": total_packets,
        "tcp_packets": tcp_packets,
        "non_tcp_packets": non_tcp_packets,
        "unique_tcp_flows": len(flow_results),
        "tcp_flags": dict(flags_count),
        "duplicate_syn_packets": duplicate_syn_packets,
        "possible_retransmissions": possible_retransmissions,
        "flows": flow_results,
    }


def display_pcap_analysis(result):
    """Display a readable TCP PCAP analysis."""

    print("\n========== NetResilience TCP PCAP Analysis ==========")

    print(f"Capture file             : {result['pcap_file']}")
    print(f"Total packets            : {result['total_packets']}")
    print(f"TCP packets              : {result['tcp_packets']}")
    print(f"Non-TCP packets          : {result['non_tcp_packets']}")
    print(f"Unique TCP flows         : {result['unique_tcp_flows']}")

    print("\nTCP Flags:")

    for flag, count in sorted(result["tcp_flags"].items()):
        print(f"  {flag:<15}: {count}")

    print("\nTCP Behavior Observations:")
    print(
        f"  Duplicate SYN packets  : "
        f"{result['duplicate_syn_packets']}"
    )
    print(
        f"  Possible retransmits   : "
        f"{result['possible_retransmissions']}"
    )

    print("\nTCP Connection Flows:")

    if not result["flows"]:
        print("  No TCP flows found.")

    for index, flow in enumerate(result["flows"], start=1):
        print(f"\n  Flow {index}")

        print(
            f"    Endpoints              : "
            f"{' <-> '.join(flow['endpoints'])}"
        )

        print(f"    Packets                : {flow['packets']}")
        print(f"    Handshake              : {flow['handshake_status']}")
        print(f"    SYN count              : {flow['syn_count']}")
        print(f"    Duplicate SYN          : {flow['duplicate_syn_count']}")
        print(
            f"    Possible retransmits   : "
            f"{flow['possible_retransmissions']}"
        )
        print(f"    FIN                    : {flow['fin_packets']}")
        print(f"    RST                    : {flow['rst_packets']}")
