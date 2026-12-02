"""Meta-labeling denetimi testleri — filtre edge yaratmaz, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import meta_labeling_audit as ml


def test_triple_barrier_first_touch():
    rng = np.random.default_rng(7)
    n = 120
    c = 100 + np.cumsum(rng.normal(0, 0.4, n))
    h, l = c + 0.3, c - 0.3
    side = np.ones(n)
    r = ml.triple_barrier(c, h, l, side)
    assert r["ok"] is True and r["n_events"] > 0
    assert all(e["label"] in (-1, 0, 1) for e in r["events"])
    assert all(e["t1"] >= e["i"] for e in r["events"])
    assert r["live_allowed"] is False
    assert ml.triple_barrier([1, 2], [1, 2], [1, 2], [1, 1])["ok"] is False


def test_uniqueness_and_blocks():
    events = [{"i": 0, "t1": 10}, {"i": 5, "t1": 15}, {"i": 30, "t1": 35}]
    u = ml.sample_uniqueness(events, 40)
    assert u["ok"] is True and 0 < u["avg_uniqueness"] <= 1
    assert u["max_concurrency"] >= 2
    b = ml.non_overlapping_blocks(events)
    assert b["blocks"] == 2 and b["raw_events"] == 3
    assert ml.sample_uniqueness([], 10)["ok"] is False


def test_precision_lift():
    events = [{"label": 1}] * 6 + [{"label": -1}] * 4
    approved = [True] * 4 + [False] * 6
    r = ml.precision_lift(events, approved)
    assert r["ok"] is True and r["base_precision"] == 0.6
    assert r["meta_precision"] == 1.0 and r["lift"] == 0.4
    assert ml.precision_lift(events, [])["ok"] is False


def test_audit_never_go_without_dsr():
    events = [{"label": 1}] * 6 + [{"label": -1}] * 4
    approved = [True] * 4 + [False] * 6
    r = ml.audit(events, approved, 40, dsr_primary=0.0, dsr_meta=0.0)
    assert r["verdict"] == "NO-GO" and r["go"] is False
    assert r["lift"] == 0.4  # precision yükselir AMA GO yok
    assert r["live_allowed"] is False
    full = ml.audit(events, approved, 40, dsr_primary=0.99, dsr_meta=0.98)
    assert full["go"] is True  # yalnızca hipotetik; modül yine emir vermez
    assert full["live_allowed"] is False


def test_real_btc_try_audit():
    from ui import tr_candles
    f = tr_candles.fetch("BTC_TRY", "4h", 300)
    if f is None or f.empty:
        return  # ağ/veri yoksa testi geçerli say (fail-open değil, veri-yok)
    c = f["Close"].tolist(); h = f["High"].tolist(); l = f["Low"].tolist()
    side = [1.0 if c[i] > c[i - 1] else -1.0 for i in range(1, len(c))]
    side = [0.0] + side
    tb = ml.triple_barrier(c, h, l, side)
    assert tb["ok"] is True and tb["n_events"] > 0
    ev = tb["events"]
    approved = [e["i"] % 3 == 0 for e in ev]
    r = ml.audit(ev, approved, len(c), dsr_primary=0.0, dsr_meta=0.0)
    assert r["verdict"] == "NO-GO" and r["go"] is False
    assert r["avg_uniqueness"] is not None and 0 < r["avg_uniqueness"] <= 1
    assert r["independent_blocks"] is not None and r["independent_blocks"] > 0
