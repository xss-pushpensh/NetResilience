import pytest
from unittest.mock import patch

from netresilience.congestion import (
    _summarize,
    get_congestion_algorithms,
    run_congestion_experiment,
)


def test_summary_calculations():
    result = _summarize([10, 20, 30])
    assert result["mean"] == 20
    assert result["median"] == 20
    assert result["min"] == 10
    assert result["max"] == 30


def test_empty_summary():
    assert _summarize([None, None])["mean"] is None


@patch("netresilience.congestion._sysctl_read")
def test_algorithm_detection(mock_read):
    mock_read.side_effect = ["reno cubic", "cubic"]
    result = get_congestion_algorithms()
    assert result["available"] == ["reno", "cubic"]
    assert result["current"] == "cubic"
    assert result["bbr_available"] is False


@patch("netresilience.congestion._sysctl_read")
def test_reject_unsupported_algorithm(mock_read):
    mock_read.side_effect = ["reno cubic", "cubic"]
    with pytest.raises(ValueError):
        run_congestion_experiment(
            host="test-server",
            algorithms=["bbr"],
            runs=1,
        )


@patch("netresilience.congestion.run_benchmark")
@patch("netresilience.congestion._sysctl_read")
def test_experiment_uses_socket_algorithm(mock_read, mock_benchmark):
    mock_read.side_effect = [
        "reno cubic",
        "cubic",
        "cubic",
    ]
    mock_benchmark.return_value = {
        "throughput": {
            "received_mbps": 100,
            "sender_retransmissions": 2,
        },
        "latency": {
            "average_ms": 5,
            "min_ms": 3,
            "max_ms": 8,
            "packet_loss_percent": 0,
        },
    }

    result = run_congestion_experiment(
        host="test-server",
        algorithms=["cubic"],
        runs=1,
    )

    assert result["host_setting_unchanged"] is True
    assert result["results"][0]["algorithm"] == "cubic"
    assert result["results"][0]["summary"]["throughput_mbps"]["mean"] == 100

    assert mock_benchmark.call_args.kwargs["congestion_control"] == "cubic"


def test_reject_invalid_run_count():
    with pytest.raises(ValueError):
        run_congestion_experiment(
            host="test-server",
            algorithms=["cubic"],
            runs=0,
        )


def test_empty_algorithm_list():
    with pytest.raises(ValueError):
        run_congestion_experiment(
            host="test-server",
            algorithms=[],
            runs=1,
        )
