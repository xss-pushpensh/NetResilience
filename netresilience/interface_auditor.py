import subprocess
import re


def read_sysctl(key):
    try:
        result = subprocess.run(
            ["sysctl", "-n", key],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass

    return None


def get_interfaces():
    try:
        result = subprocess.run(
            ["ip", "-o", "link", "show"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True
        )

        interfaces = []

        for line in result.stdout.splitlines():
            match = re.match(r"\d+:\s+([^:@]+)", line)
            if match:
                interfaces.append(match.group(1))

        return interfaces

    except (OSError, subprocess.SubprocessError):
        return []


def calculate_effective(setting, global_value, interface_value):
    """Calculate effective values for selected Linux IPv4 settings."""

    if global_value is None or interface_value is None:
        return "Unknown"

    try:
        global_num = int(global_value)
        interface_num = int(interface_value)
    except ValueError:
        return "Unknown"

    if setting == "rp_filter":
        return max(global_num, interface_num)

    if setting in ("accept_redirects", "send_redirects"):
        return int(global_num == 1 or interface_num == 1)

    return interface_num


def audit_interfaces():
    interfaces = get_interfaces()
    results = []

    settings = [
        ("rp_filter", "Reverse path filtering"),
        ("accept_redirects", "ICMP redirect acceptance"),
        ("send_redirects", "ICMP redirect sending"),
        ("log_martians", "Martian packet logging")
    ]

    for interface in interfaces:
        for key, description in settings:

            global_value = read_sysctl(f"net.ipv4.conf.all.{key}")
            interface_value = read_sysctl(
                f"net.ipv4.conf.{interface}.{key}"
            )

            effective = calculate_effective(
                key, global_value, interface_value
            )

            results.append({
                "interface": interface,
                "setting": description,
                "global": global_value or "Unavailable",
                "interface_value": interface_value or "Unavailable",
                "effective": effective
            })

    return results


def display_interface_audit():
    results = audit_interfaces()

    print("\n========== INTERFACE SECURITY AUDIT ==========\n")

    if not results:
        print("No interfaces found or unable to inspect interfaces.")
        return

    for item in results:
        print(f"Interface: {item['interface']}")
        print(f"Setting: {item['setting']}")
        print(f"Global value: {item['global']}")
        print(f"Interface value: {item['interface_value']}")
        print(f"Calculated effective value: {item['effective']}")
        print("-" * 50)

    interfaces = set(x["interface"] for x in results)

    print("\n========== AUDIT SUMMARY ==========")
    print(f"Interfaces inspected: {len(interfaces)}")
    print(f"Total settings inspected: {len(results)}")
    print("Effective values are calculated for selected IPv4 settings.")
    print("These are configuration observations, not vulnerability verdicts.")


if __name__ == "__main__":
    display_interface_audit()
