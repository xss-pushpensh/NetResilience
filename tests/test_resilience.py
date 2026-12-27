import pytest

from netresilience.resilience import (
    validate_impairment,
    calculate_resilience_metrics,
    build_netem_command,
)


def test_valid_packet_loss_configuration():
    assert validate_impairment(loss_percent=5) is True


def test_valid_delay_and_jitter_configuration():
    assert validate_impairment(delay_ms=100, jitter_ms=20) is True


def test_reject_negative_delay():
    with pytest.raises(ValueError):
        validate_impairment(delay_ms=-1)


def test_reject_jitter_without_delay():
    with pytest.raises(ValueError):
        validate_impairment(jitter_ms=10)


def test_reject_jitter_greater_than_delay():
    with pytest.raises(ValueError):
        validate_impairment(delay_ms=10, jitter_ms=20)


def test_reject_invalid_packet_loss():
    with pytest.raises(ValueError):
        validate_impairment(loss_percent=101)


def test_reject_empty_impairment():
    with pytest.raises(ValueError):
        validate_impairment()


def test_calculate_throughput_and_latency_changes():
    baseline = {
        "throughput": {"received_mbps": 100},
        "latency": {"average_ms": 10},
    }
    impaired = {
        "throughput": {"received_mbps": 70},
        "latency": {"average_ms": 15},
    }

    result = calculate_resilience_metrics(baseline, impaired)

    assert result["throughput_change_percent"] == -30
    assert result["latency_change_ms"] == 5
    assert result["latency_change_percent"] == 50


def test_missing_latency_is_handled():
    result = calculate_resilience_metrics(
        {"throughput": {"received_mbps": 100}},
        {"throughput": {"received_mbps": 80}},
    )

    assert result["throughput_change_percent"] == -20
    assert result["latency_change_ms"] is None


def test_netem_command_contains_packet_loss():
    command = build_netem_command(
        "eth0",
        loss_percent=5,
    )

    assert command[-2:] == ["loss", "5%"]


def test_netem_command_contains_delay_and_jitter():
    command = build_netem_command(
        "eth0",
        delay_ms=100,
        jitter_ms=20,
    )

    assert "100ms" in command
    assert "20ms" in command
