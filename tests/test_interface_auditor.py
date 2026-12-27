from netresilience.interface_auditor import calculate_effective


def test_rp_filter_strictest_value():
    assert calculate_effective("rp_filter", "0", "2") == 2


def test_rp_filter_global_value():
    assert calculate_effective("rp_filter", "1", "0") == 1


def test_redirect_acceptance_enabled():
    assert calculate_effective("accept_redirects", "0", "1") == 1


def test_redirect_acceptance_disabled():
    assert calculate_effective("accept_redirects", "0", "0") == 0


def test_redirect_sending_enabled():
    assert calculate_effective("send_redirects", "1", "0") == 1


def test_unknown_values():
    assert calculate_effective("rp_filter", None, "1") == "Unknown"
