from netresilience.config_auditor import classify


def test_syncookies_enabled():
    status, _ = classify("net.ipv4.tcp_syncookies", "1")
    assert status == "PASS"


def test_syncookies_disabled():
    status, _ = classify("net.ipv4.tcp_syncookies", "0")
    assert status == "REVIEW"


def test_tcp_sack_enabled():
    status, _ = classify("net.ipv4.tcp_sack", "1")
    assert status == "PASS"


def test_unavailable_setting():
    status, _ = classify("net.ipv4.tcp_syncookies", None)
    assert status == "UNKNOWN"


def test_ipv4_forwarding_enabled():
    status, _ = classify("net.ipv4.ip_forward", "1")
    assert status == "INFO"
