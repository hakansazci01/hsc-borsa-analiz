"""HODL/DCA/Grid karşılaştırma testleri — canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import strategy_comparison as sc


def test_hodl_and_dca():
    up = list(np.linspace(100, 120, 100))
    h = sc.hodl(up, 506.0)
    assert h["ok"] is True and h["gross"] > 0 and h["net"] < h["gross"]
    d = sc.dca(up, 506.0, n_entries=10)
    assert d["ok"] is True and d["entries"] == 10 and d["cost"] > h["cost"]
    assert sc.hodl([1, 2])["ok"] is False
    assert sc.dca(up, 506.0, n_entries=1)["ok"] is False


def test_compare_and_audit():
    rng = np.random.default_rng(19)
    c = 100 + np.cumsum(rng.normal(0, 0.5, 160))
    regs = ["yatay"] * 160
    r = sc.compare(c, c + 0.3, c - 0.3, regs)
    assert r["ok"] is True and set(r["rows"]) == {"HODL", "DCA", "GRID"}
    a = sc.audit(c, c + 0.3, c - 0.3, regs)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["best"] in ("HODL", "DCA", "GRID") and a["live_allowed"] is False
