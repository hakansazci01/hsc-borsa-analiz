"""Purged K-Fold + CPCV testleri — sızıntı yok, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import purged_cv as pc


def test_purged_kfold_no_leakage():
    n = 200
    t1 = np.arange(n) + 8  # çakışan etiketler
    r = pc.purged_kfold(n, t1, k=5, embargo=0.05)
    assert r["ok"] is True and r["n_splits"] == 5
    assert r["leakage_free"] is True
    assert r["embargo"] > 0
    for s in r["splits"]:
        assert not set(s["train"]) & set(s["test"])
        assert all(int(j) < s["test_start"] or int(j) >= s["test_end"] + s["embargo"]
                   for j in s["train"])
    assert pc.purged_kfold(10, t1[:10])["ok"] is False


def test_cpcv_all_combinations():
    n = 180
    t1 = np.arange(n) + 6
    r = pc.cpcv(n, t1, n_groups=6, n_test=2, embargo=0.01)
    assert r["ok"] is True and r["n_paths"] == 15
    assert r["leakage_free"] is True
    assert all(len(s["test"]) > 0 and len(s["train"]) > 0 for s in r["splits"])
    assert pc.cpcv(20, np.arange(20) + 2, n_groups=6, n_test=2)["ok"] is False


def test_validate_detects_violation():
    t1 = np.arange(50) + 8
    pts = list(range(20, 30))
    bad = [{"test_start": 20, "test_end": 30, "embargo": 2,
            "train": [18, 25, 40], "test_points": pts}]
    v = pc.validate_splits(bad, t1)
    assert v["leakage_free"] is False and v["violations"] >= 2
    good = [{"test_start": 20, "test_end": 30, "embargo": 2,
             "train": [5, 10, 35], "test_points": pts}]
    assert pc.validate_splits(good, t1)["leakage_free"] is True


def test_audit_never_go():
    n = 120
    a = pc.audit(n, np.arange(n) + 5)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["cpcv_paths"] == 15 and a["leakage_free"] is True
    assert a["live_allowed"] is False


def test_real_btc_try_labels():
    from ui import meta_labeling_audit as ml
    from ui import tr_candles
    f = tr_candles.fetch("BTC_TRY", "4h", 200)
    if f is None or f.empty:
        return
    c = f["Close"].tolist()
    side = [0.0] + [1.0 if c[i] > c[i - 1] else -1.0 for i in range(1, len(c))]
    tb = ml.triple_barrier(c, f["High"].tolist(), f["Low"].tolist(), side)
    if not tb["ok"]:
        return
    t1 = np.asarray([e["t1"] for e in tb["events"]], dtype=float)
    a = pc.audit(len(t1), t1)
    assert a["leakage_free"] is True and a["go"] is False
