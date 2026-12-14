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
    assert r["ok"] is True and set(r["rows"]) == {"HODL", "DCA", "GRID", "TREND", "MM", "BOLL"}
    a = sc.audit(c, c + 0.3, c - 0.3, regs)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["best"] in ("HODL", "DCA", "GRID", "TREND", "MM", "BOLL") and a["live_allowed"] is False


def test_bollinger_ortalamaya_donus():
    # Düzenli dip: alt banttan alıp orta banda dönünce satar.
    salinen = []
    for _ in range(4):
        salinen += [100.0] * 30 + [80.0] + [100.0] * 10
    b = sc.bollinger(salinen, 506.0)
    assert b["ok"] is True and b["trades"] >= 2
    assert b["net"] <= b["gross"]  # maliyet düşülür
    assert b["live_allowed"] is False
    # Kısa/geçersiz veri fail-closed
    assert sc.bollinger([1, 2, 3])["ok"] is False
    sabit = sc.bollinger([100.0] * 100, 506.0)
    assert sabit["ok"] is True and sabit["trades"] == 0 and sabit["net"] == 0.0


def test_trend_donchian():
    # Güçlü yükseliş: trend takip pozisyonda kalır ve brüt pozitif olur.
    up = [100.0 + i for i in range(120)]
    t = sc.trend(up, 506.0)
    assert t["ok"] is True and t["gross"] > 0
    assert t["acik"] is True and t["trades"] >= 1
    assert t["net"] < t["gross"]  # maliyet düşülür
    assert t["live_allowed"] is False

    # Kısa veri -> fail-closed, uydurma sonuç yok.
    assert sc.trend([1, 2, 3])["ok"] is False
    assert sc.trend([0.0] * 100)["ok"] is False

    # Yatay gürültü: trend takip HODL'dan farklı bir tur sayısı üretir ama
    # her durumda maliyet raporlanır.
    rng = np.random.default_rng(3)
    yatay = 100 + np.cumsum(rng.normal(0, 0.2, 200))
    t2 = sc.trend(yatay, 506.0)
    assert t2["ok"] is True and t2["cost"] >= 0
