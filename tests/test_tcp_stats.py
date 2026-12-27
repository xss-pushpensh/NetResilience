from netresilience.tcp_stats import (
    SELECTED_KEYS,
    analyze_tcp_delta,
    calculate_delta,
)


def test_retransmission_ratio():
    result = analyze_tcp_delta({
        "OutSegs": 1000,
        "RetransSegs": 20
    })
    assert result["retransmission_percentage"] == 2.0


def test_zero_outbound_traffic():
    result = analyze_tcp_delta({
        "OutSegs": 0,
        "RetransSegs": 0
    })
    assert result["measurement_status"] == "NO_OUTBOUND_TRAFFIC"


def test_counter_reset():
    result = analyze_tcp_delta({
        "OutSegs": None,
        "RetransSegs": None
    })
    assert result["measurement_status"] == "COUNTER_RESET"


def test_calculate_delta():
    before_stats = {key: 100 for key in SELECTED_KEYS}
    after_stats = {key: 100 for key in SELECTED_KEYS}

    before_stats["OutSegs"] = 100
    after_stats["OutSegs"] = 150
    before_stats["RetransSegs"] = 5
    after_stats["RetransSegs"] = 8

    before = {"statistics": before_stats}
    after = {"statistics": after_stats}

    delta = calculate_delta(before, after)

    assert delta["OutSegs"] == 50
    assert delta["RetransSegs"] == 3


def test_calculate_delta_detects_counter_reset():
    before_stats = {key: 100 for key in SELECTED_KEYS}
    after_stats = {key: 100 for key in SELECTED_KEYS}

    before_stats["OutSegs"] = 500
    after_stats["OutSegs"] = 10

    delta = calculate_delta(
        {"statistics": before_stats},
        {"statistics": after_stats}
    )

    assert delta["OutSegs"] is None


def test_current_established_connections_can_decrease():
    before_stats = {key: 100 for key in SELECTED_KEYS}
    after_stats = {key: 100 for key in SELECTED_KEYS}

    before_stats["CurrEstab"] = 5
    after_stats["CurrEstab"] = 2

    delta = calculate_delta(
        {"statistics": before_stats},
        {"statistics": after_stats}
    )

    assert delta["CurrEstab"] == -3
