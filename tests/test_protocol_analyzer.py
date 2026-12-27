from scapy.all import Ether, IP, TCP, wrpcap

from netresilience.protocol_analyzer import analyze_pcap


def test_complete_tcp_handshake(tmp_path):
    pcap = tmp_path / "handshake.pcap"

    packets = [
        Ether() / IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="S"),

        Ether() / IP(src="10.0.0.2", dst="10.0.0.1") /
        TCP(sport=80, dport=40000, flags="SA"),

        Ether() / IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="A"),
    ]

    wrpcap(str(pcap), packets)
    result = analyze_pcap(pcap)

    assert result["tcp_packets"] == 3
    assert result["unique_tcp_flows"] == 1
    assert result["tcp_flags"]["SYN"] == 1
    assert result["tcp_flags"]["SYN-ACK"] == 1
    assert result["flows"][0]["handshake_status"] == "COMPLETE_EVIDENCE"


def test_incomplete_handshake(tmp_path):
    pcap = tmp_path / "incomplete.pcap"

    packets = [
        Ether() / IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="S"),

        Ether() / IP(src="10.0.0.2", dst="10.0.0.1") /
        TCP(sport=80, dport=40000, flags="SA"),
    ]

    wrpcap(str(pcap), packets)
    result = analyze_pcap(pcap)

    assert result["flows"][0]["handshake_status"] == "INCOMPLETE_EVIDENCE"


def test_rst_packet_count(tmp_path):
    pcap = tmp_path / "reset.pcap"

    packet = (
        Ether() /
        IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="R")
    )

    wrpcap(str(pcap), [packet])
    result = analyze_pcap(pcap)

    assert result["tcp_flags"]["RST"] == 1
    assert result["flows"][0]["rst_packets"] == 1


def test_missing_pcap():
    import pytest

    with pytest.raises(FileNotFoundError):
        analyze_pcap("missing_capture.pcap")


def test_duplicate_syn_detection(tmp_path):
    pcap = tmp_path / "duplicate_syn.pcap"

    syn = (
        Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02") /
        IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="S", seq=1000)
    )

    wrpcap(str(pcap), [syn, syn.copy()])

    result = analyze_pcap(pcap)

    assert result["duplicate_syn_packets"] == 1
    assert result["flows"][0]["duplicate_syn_count"] == 1


def test_repeated_data_segment_detection(tmp_path):
    pcap = tmp_path / "repeated_data.pcap"

    packet = (
        Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02") /
        IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="PA", seq=1000, ack=2000) /
        b"NetResilience test payload"
    )

    wrpcap(str(pcap), [packet, packet.copy()])

    result = analyze_pcap(pcap)

    assert result["possible_retransmissions"] == 1
    assert result["flows"][0]["possible_retransmissions"] == 1


def test_fin_packet_tracking(tmp_path):
    pcap = tmp_path / "fin_test.pcap"

    packet = (
        Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02") /
        IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="FA")
    )

    wrpcap(str(pcap), [packet])

    result = analyze_pcap(pcap)

    assert result["tcp_flags"]["FIN"] == 1
    assert result["flows"][0]["fin_packets"] == 1


def test_multiple_tcp_flows(tmp_path):
    pcap = tmp_path / "multiple_flows.pcap"

    packets = [
        Ether() / IP(src="10.0.0.1", dst="10.0.0.2") /
        TCP(sport=40000, dport=80, flags="S"),

        Ether() / IP(src="10.0.0.3", dst="10.0.0.4") /
        TCP(sport=41000, dport=443, flags="S"),
    ]

    wrpcap(str(pcap), packets)

    result = analyze_pcap(pcap)

    assert result["tcp_packets"] == 2
    assert result["unique_tcp_flows"] == 2
