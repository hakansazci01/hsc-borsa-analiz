"""Maliyet rejimi testleri — rejim maliyeti sabit modeli aşar, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import cost_regime as cr


def test_regime_series_causal():
    rng = np.random.default_rng(4)
    r = rng.normal(0, 0.01, 200)
    v = np.exp(rng.normal(0, 0.3, 200))
    s = cr.regime_series(r, v, window=40)
    assert s["ok"] is True and s["n"] == 200
    assert len(s["vol_z"]) == 200 and len(s["regimes"]) == 200
    # ilk 10 bar z-score 0 (ısınma)
    assert all(z == 0.0 for z in s["vol_z"][:10])
    assert cr.regime_series([0.1] * 5, [1] * 5)["ok"] is False


def test_regime_cost_widens():
    calm = cr.regime_cost(0.0, 0.0, 0.0)
    hot = cr.regime_cost(2.0, -2.0, 0.3)
    assert calm["ok"] is True and hot["ok"] is True
    assert hot["spread_bps"] > calm["spread_bps"]
    assert hot["slippage_bps"] > calm["slippage_bps"]
    assert hot["round_trip_bps"] > calm["round_trip_bps"]
    assert hot["live_allowed"] is False
    assert abs(calm["round_trip_bps"] - calm["fixed_round_trip_bps"]) < 1e-6


def test_net_after_cost():
    n = cr.net_after_cost(50, 60)
    assert n["net_bps"] == -10 and n["profitable"] is False and n["verdict"] == "NO-GO"
    p = cr.net_after_cost(100, 60)
    assert p["profitable"] is True and p["live_allowed"] is False
    assert cr.net_after_cost(None, 10)["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(9)
    r = np.r_[rng.normal(0, 0.005, 150), rng.normal(0, 0.02, 50)]
    v = np.r_[np.ones(150), np.exp(rng.normal(0, 0.4, 50))]
    reg = cr.regime_series(r, v, window=40)
    a = cr.audit(reg)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["worst_regime_bps"] > a["fixed_bps"] and a["bars_over_fixed"] > 0
    assert a["live_allowed"] is False


def test_real_btc_try_cost_regime():
    from ui import tr_candles
    f = tr_candles.fetch("BTC_TRY", "4h", 300)
    if f is None or f.empty or "Volume" not in f.columns:
        return
    c = f["Close"].tolist()
    r = np.diff(np.log(c)).tolist()
    v = f["Volume"].tolist()
    reg = cr.regime_series(r, v, window=40)
    if not reg["ok"]:
        return
    a = cr.audit(reg)
    assert a["verdict"] == "NO-GO" and a["worst_regime_bps"] >= a["fixed_bps"]
