import os

os.environ.setdefault("INFLUX_TOKEN", "dummy-ci-token")

from scripts.decision_engine import MAX_LOSS_PCT, MAX_RTT_MS, evaluate_path  # noqa: E402

HEALTHY = {"rtt": 20.0, "loss": 0.0}
HIGH_RTT = {"rtt": MAX_RTT_MS + 50.0, "loss": 0.0}
HIGH_LOSS = {"rtt": 30.0, "loss": MAX_LOSS_PCT + 3.0}


def test_no_data_holds_path():
    assert evaluate_path(None, HEALTHY, "MPLS", 1, 0) == ("HOLD", "MPLS", 1, 0)


def test_healthy_mpls_holds():
    assert evaluate_path(HEALTHY, HEALTHY, "MPLS", 0, 0) == ("HOLD", "MPLS", 0, 1)


def test_failover_after_three_bad_samples():
    action, path, bad, good = evaluate_path(HIGH_RTT, HEALTHY, "MPLS", 0, 0)
    assert (action, path, bad, good) == ("HOLD", "MPLS", 1, 0)

    action, path, bad, good = evaluate_path(HIGH_LOSS, HEALTHY, "MPLS", bad, good)
    assert (action, path, bad, good) == ("HOLD", "MPLS", 2, 0)

    assert evaluate_path(HIGH_RTT, HEALTHY, "MPLS", bad, good) == (
        "SWITCH_TO_INET",
        "INET",
        0,
        0,
    )


def test_no_failover_if_both_links_are_bad():
    action, path, bad, good = evaluate_path(HIGH_RTT, HIGH_LOSS, "MPLS", 2, 0)
    assert (action, path, bad, good) == ("HOLD", "MPLS", 3, 0)


def test_failback_after_five_good_samples():
    good = 0
    for expected in range(1, 5):
        action, path, _bad, good = evaluate_path(HEALTHY, HEALTHY, "INET", 0, good)
        assert (action, path, good) == ("HOLD", "INET", expected)

    assert evaluate_path(HEALTHY, HEALTHY, "INET", 0, good) == (
        "SWITCH_TO_MPLS",
        "MPLS",
        0,
        0,
    )
