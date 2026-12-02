"""Grid P&L ayrıştırma testleri — mekanizma, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import grid_attribution as ga


def test_efficiency_ratio_and_regimes():
    trend = np.linspace(100, 140, 80)
    rng = np.random.default_rng(2)
    sideways = 100 + np.cumsum(rng.normal(0, 0.1, 80))
    er1 = ga.efficiency_ratio(trend, 20)
    er2 = ga.efficiency_ratio(sideways, 20)
    assert er1["ok"] and er2["ok"]
    assert np.mean(er1["er"][20:]) > np.mean(er2["er"][20:])
    r1 = ga.classify_regimes(er1["er"])
    assert r1["ok"] and r1["counts"]["trend"] > 0
    assert ga.efficiency_ratio([1, 2, 3], 20)["ok"] is False


def test_attribution_finds_worst():
    p = [1.0] * 10 + [-2.0] * 5 + [0.5] * 5
    regs = ["yatay"] * 10 + ["trend"] * 5 + ["karisik"] * 5
    a = ga.attribution(p, regs)
    assert a["ok"] is True and a["worst_regime"] == "trend"
    assert a["total_pnl"] == 2.5
    assert ga.attribution([1], [])["ok"] is False


def test_audit_never_go():
    a = ga.audit([-1.0, 1.0, -1.0], ["trend", "yatay", "karisik"])
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False


def test_real_btc_try_attribution():
    from ui import tr_candles
    f = tr_candles.fetch("BTC_TRY", "4h", 300)
    if f is None or f.empty:
        return
    c = f["Close"].tolist()
    er = ga.efficiency_ratio(c, 20)
    if not er["ok"]:
        return
    regs = ga.classify_regimes(er["er"])["regimes"]
    sim = ga.simulate_grid(c, f["High"].tolist(), f["Low"].tolist(), regs)
    if not sim["ok"]:
        return
    a = ga.audit(sim["pnl"], regs)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["worst_regime"] in ("trend", "yatay", "karisik")
