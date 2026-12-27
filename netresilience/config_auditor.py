import subprocess


SETTINGS = {
    "net.ipv4.tcp_syncookies": "SYN cookies",
    "net.ipv4.tcp_max_syn_backlog": "TCP SYN backlog",
    "net.ipv4.tcp_synack_retries": "SYN-ACK retries",
    "net.ipv4.tcp_sack": "TCP Selective Acknowledgements",
    "net.ipv4.tcp_timestamps": "TCP timestamps",
    "net.ipv4.conf.all.rp_filter": "Reverse path filtering (all)",
    "net.ipv4.conf.default.rp_filter": "Reverse path filtering (default)",
    "net.ipv4.ip_forward": "IPv4 forwarding",
    "net.ipv4.conf.all.accept_redirects": "ICMP redirect acceptance (all)",
    "net.ipv4.conf.default.accept_redirects": "ICMP redirect acceptance (default)",
    "net.ipv4.conf.all.send_redirects": "ICMP redirect sending (all)",
    "net.ipv4.conf.all.log_martians": "Martian packet logging",
    "net.ipv4.tcp_rfc1337": "TCP TIME-WAIT assassination protection",
}


def read_sysctl(key):
    try:
        result = subprocess.run(
            ["sysctl", "-n", key],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


def classify(key, value):
    if value is None:
        return "UNKNOWN", "Setting unavailable on this kernel."

    if key == "net.ipv4.tcp_syncookies":
        return (
            ("PASS", "SYN cookies are enabled.")
            if value == "1" else
            ("REVIEW", "Consider enabling SYN cookies.")
        )

    if key == "net.ipv4.tcp_max_syn_backlog":
        return (
            ("REVIEW", "Review backlog capacity for your workload.")
            if int(value) < 128 else
            ("INFO", "Backlog value recorded; suitability depends on workload.")
        )

    if key == "net.ipv4.tcp_sack":
        return (
            ("PASS", "TCP SACK is enabled.")
            if value == "1" else
            ("REVIEW", "Review the performance impact of disabling SACK.")
        )

    if key in (
        "net.ipv4.conf.all.rp_filter",
        "net.ipv4.conf.default.rp_filter"
    ):
        descriptions = {
            "0": ("REVIEW", "Reverse path filtering is disabled."),
            "1": ("INFO", "Strict reverse path filtering is configured."),
            "2": ("INFO", "Loose reverse path filtering is configured.")
        }
        return descriptions.get(
            value,
            ("UNKNOWN", "Unrecognized reverse path filtering value.")
        )

    if key == "net.ipv4.ip_forward":
        return (
            ("INFO", "IPv4 forwarding is enabled; check whether routing is intended.")
            if value == "1" else
            ("INFO", "IPv4 forwarding is disabled.")
        )

    if "accept_redirects" in key or "send_redirects" in key:
        return (
            ("REVIEW", "Redirects are enabled; assess whether this is required.")
            if value == "1" else
            ("INFO", "Redirects are disabled.")
        )

    if key == "net.ipv4.conf.all.log_martians":
        return (
            ("PASS", "Martian packet logging is enabled.")
            if value == "1" else
            ("INFO", "Martian packet logging is disabled.")
        )

    if key == "net.ipv4.tcp_rfc1337":
        return (
            ("PASS", "TCP RFC1337 protection is enabled.")
            if value == "1" else
            ("REVIEW", "Consider whether TIME-WAIT assassination protection is appropriate.")
        )

    if key == "net.ipv4.tcp_timestamps":
        return (
            ("INFO", "TCP timestamps are enabled; assess privacy and operational requirements.")
            if value == "1" else
            ("INFO", "TCP timestamps are disabled.")
        )

    if key == "net.ipv4.tcp_synack_retries":
        return "INFO", "Review this value against connection reliability requirements."

    return "INFO", "Record this setting and assess it against your system requirements."


def audit_tcp_configuration():
    findings = []

    for key, description in SETTINGS.items():
        value = read_sysctl(key)
        status, recommendation = classify(key, value)

        findings.append({
            "setting": description,
            "key": key,
            "value": value if value is not None else "Unavailable",
            "status": status,
            "recommendation": recommendation
        })

    return findings


def display_audit():
    findings = audit_tcp_configuration()

    print("\n========== NETRESILIENCE TCP SECURITY AUDIT ==========\n")

    for item in findings:
        print(f"[{item['status']}] {item['setting']}")
        print(f"  Kernel key: {item['key']}")
        print(f"  Current value: {item['value']}")
        print(f"  Recommendation: {item['recommendation']}\n")

    print("=============== AUDIT SUMMARY ===============")
    print(f"Total checks: {len(findings)}")
    for status in ("PASS", "INFO", "REVIEW", "UNKNOWN"):
        count = sum(item["status"] == status for item in findings)
        print(f"{status}: {count}")
    print("======================================================")


if __name__ == "__main__":
    display_audit()
