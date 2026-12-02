"""Veri kalitesi/gecikme testleri — canlı YOK."""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from ui import data_quality as dq


def test_gap_analysis():
    t0 = datetime(2026, 1, 1)
    clean = [t0 + timedelta(hours=4 * i) for i in range(30)]
    r = dq.gap_analysis(clean, 240)
    assert r["ok"] is True and r["missing_bars"] == 0 and r["clean"] is True
    gappy = clean[:10] + clean[11:]  # 10. bar eksik → 8 saatlik boşluk
    g = dq.gap_analysis(gappy, 240)
    assert g["missing_bars"] == 1 and g["gap_count"] == 1 and g["clean"] is False
    assert dq.gap_analysis([1, 2], 240)["ok"] is False


def test_staleness():
    now = datetime(2026, 1, 1, 12, 0)
    fresh = dq.staleness(now - timedelta(minutes=20), now.timestamp(), 15, 10)
    assert fresh["ok"] is True and fresh["fresh"] is True and fresh["excess_min"] == 5
    stale = dq.staleness(now - timedelta(minutes=90), now.timestamp(), 15, 10)
    assert stale["fresh"] is False and stale["excess_min"] == 75
    assert dq.staleness(None)["ok"] is False


def test_delay_distortion():
    rng = np.random.default_rng(13)
    r = rng.normal(0, 0.01, 300)
    clean = dq.delay_distortion(r, 0)
    delayed = dq.delay_distortion(r, 3)
    assert clean["ok"] is True and delayed["ok"] is True
    assert abs(delayed["delayed_ic"] - clean["clean_ic"]) > 1e-6
    assert delayed["live_allowed"] is False
    assert dq.delay_distortion([1] * 5, 1)["ok"] is False


def test_quality_factor_and_audit():
    q = dq.quality_factor(0.0, 0.0)
    assert q["factor"] == 1.0
    bad = dq.quality_factor(0.2, 60.0)
    assert bad["factor"] == 0.0
    gaps = dq.gap_analysis([datetime(2026, 1, 1) + timedelta(hours=4 * i)
                            for i in range(30)], 240)
    stale = dq.staleness(datetime(2026, 1, 1, 12), datetime(2026, 1, 1, 12, 20).timestamp())
    dist = dq.delay_distortion(np.random.default_rng(1).normal(0, 0.01, 100), 1)
    a = dq.audit(gaps, stale, dist)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["data_usable"] is True and a["live_allowed"] is False


def test_real_btc_try_quality():
    from ui import tr_candles
    f = tr_candles.fetch("BTC_TRY", "4h", 300)
    if f is None or f.empty:
        return
    g = dq.gap_analysis(f.index.tolist(), 240)
    r = np.diff(np.log(f["Close"].tolist())).tolist()
    d = dq.delay_distortion(r, 1)
    s = dq.staleness(f.index[-1], expected_delay_min=15, tolerance_min=60)
    if not (g["ok"] and d["ok"] and s["ok"]):
        return
    a = dq.audit(g, s, d)
    assert a["verdict"] == "NO-GO" and a["go"] is False
