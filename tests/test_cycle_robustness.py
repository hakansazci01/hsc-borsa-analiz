"""Boğa/ayı döngüsü sağlamlığı testleri — canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import cycle_robustness as cr


def test_split_and_check():
    rng = np.random.default_rng(27)
    # 4 dönem: yükselen, düşen, yatay, yükselen
    parts = [
        np.linspace(100, 140, 60),
        np.linspace(140, 100, 60),
        100 + np.cumsum(rng.normal(0, 0.1, 60)),
        np.linspace(100, 130, 60),
    ]
    c = np.concatenate(parts).tolist()
    sp = cr.split_cycles(c, 4)
    assert sp["ok"] is True and sp["n"] == 4
    assert any(s["cycle"] == "boğa" for s in sp["segments"])
    assert any(s["cycle"] == "ayı" for s in sp["segments"])
    r = cr.check_segment(sp["segments"][0])
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert cr.split_cycles([1, 2, 3], 4)["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(4)
    c = 100 + np.cumsum(rng.normal(0, 0.4, 300))
    a = cr.audit(c, 4)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["n_segments"] == 4 and a["live_allowed"] is False
