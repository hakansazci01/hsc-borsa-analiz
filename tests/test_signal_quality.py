"""Sinyal kalite analitiği testleri — kar odaklı ön doğrulama, edge iddiası YOK."""

from __future__ import annotations

import math

from ui import signal_quality as sq


def test_spearman_ic_perfect_positive_and_negative():
    x = list(range(40))
    assert sq.spearman_ic(x, x)["ic"] == 1.0
    assert sq.spearman_ic(x, [-v for v in x])["ic"] == -1.0


def test_spearman_ic_cost_reduces_information():
    import random
    rng = random.Random(7)
    sig = [rng.uniform(-1, 1) for _ in range(60)]
    fwd = [s * 0.01 + rng.uniform(-0.005, 0.005) for s in sig]
    gross = sq.spearman_ic(sig, fwd)["ic"]
    net = sq.spearman_ic(sig, fwd, cost_pct=0.004)["ic"]
    assert net is not None and gross is not None
    assert net <= gross


def test_small_sample_is_not_reliable():
    out = sq.spearman_ic([1, 2, 3], [0.01, 0.02, 0.03])
    assert out["reliable"] is False
    assert out["n"] == 3


def test_hit_rate_by_horizon_and_cost():
    sig = [1.0] * 30
    fwd = [0.01] * 30
    gross = sq.hit_rate_by_horizon(sig, {1: fwd})["1"]
    net = sq.hit_rate_by_horizon(sig, {1: fwd}, cost_pct=0.02)["1"]
    assert gross["hit_rate"] == 1.0 and gross["reliable"] is True
    assert net["hit_rate"] == 0.0


def test_decay_and_turnover():
    x = list(range(50))
    fwds = {1: x, 5: [v * 0.4 + ((-1) ** i) * 3.0 for i, v in enumerate(x)],
            20: [-v for v in x]}
    d = sq.signal_decay(x, fwds)
    assert set(d["ic_curve"]) == {"1", "5", "20"}
    assert d["ic_curve"]["1"] > d["ic_curve"]["5"]
    t = sq.turnover([1, 1, -1, -1, 1])
    assert t["flips"] == 2
    assert abs(t["turnover"] - 0.5) < 1e-9


def test_breadth_and_report_never_claim_edge():
    b = sq.breadth({"A": [1, 1], "B": [-1, -1], "C": [1, 1], "D": [1, 1]})
    assert b["breadth"] == 0.75 and b["symbols"] == 4
    r = sq.report([1] * 40, {1: [0.01] * 40}, cost_pct=0.001,
                  signal_matrix={"A": [1]})
    assert r["edge_claim"] is False
    assert r["live_allowed"] is False


def test_fail_closed_on_garbage():
    assert sq.spearman_ic([float("nan")] * 5, [1] * 5)["ic"] is None
    assert sq.turnover([])["turnover"] is None
    assert sq.breadth(None)["breadth"] is None
    assert sq.report([], {})["ic"]["ic"] is None
