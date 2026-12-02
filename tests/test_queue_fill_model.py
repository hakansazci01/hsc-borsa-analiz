"""Kuyruk/dolum modeli testleri — backtest abartısı, canlı YOK."""

from __future__ import annotations

from ui import queue_fill_model as qf


def test_queue_fill_probability():
    fast = qf.queue_fill_probability(1, 5.0, 0.0, 2.0)
    slow = qf.queue_fill_probability(20, 5.0, 0.0, 2.0)
    assert fast["ok"] is True and slow["ok"] is True
    assert fast["fill_probability"] > slow["fill_probability"]
    assert qf.queue_fill_probability(5, 1.0, 1.0)["fill_probability"] == 0.0
    assert qf.queue_fill_probability(None, 1.0)["ok"] is False


def test_conditional_fill():
    c = qf.conditional_fill(0.4, 0.5)
    assert c["ok"] is True and c["p_adverse"] == 0.6
    assert c["p_favorable"] == 0.2 and c["selection_ratio"] == 3.0
    assert qf.conditional_fill(2.0)["ok"] is False


def test_backtest_correction():
    r = qf.backtest_correction(70, assumed_fill=1.0, actual_fill=0.5,
                               cost_bps=60, drift_bps=-1)
    assert r["ok"] is True
    assert r["backtest_net_bps"] == 10.0
    assert r["real_net_bps"] < r["backtest_net_bps"]
    assert r["overstatement_bps"] > 0
    assert qf.backtest_correction(None)["ok"] is False


def test_audit_never_go():
    a = qf.audit(70, 10, 4.0, cancel_rate=1.0, horizon_bars=2.0,
                 toxicity=0.5, cost_bps=60)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert 0 < a["fill_probability"] <= 1
    assert a["overstatement_bps"] > 0
    assert a["live_allowed"] is False


def test_grid_backtest_overstatement():
    """Grid backtest 1 bp net varsayar; dolum + aleyhe seçim bunu negatif yapar."""
    gross = 61
    assumed = qf.backtest_correction(gross, assumed_fill=1.0, actual_fill=1.0,
                                     cost_bps=60, drift_bps=0)["backtest_net_bps"]
    real = qf.backtest_correction(gross, actual_fill=0.55, cost_bps=60,
                                  drift_bps=-2.0)["real_net_bps"]
    assert assumed == 1.0 and real < 0
