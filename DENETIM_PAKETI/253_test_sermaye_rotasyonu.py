# -*- coding: utf-8 -*-
"""::DEV240 — gerçek bakiye okuma ve parçalı rotasyon planı."""
from __future__ import annotations

from ui import order_gate, sermaye_rotasyonu as sr


def _hesap():
    return True, {"data": {"accountAssets": [
        {"asset": "TRY", "free": "100", "locked": "0"},
        {"asset": "BNB", "free": "0.1", "locked": "0"},
        {"asset": "XLM", "free": "50", "locked": "0"},
    ]}}


def test_bilanco_gerek_degerler(monkeypatch):
    monkeypatch.setattr(sr.bnb_public_data, "usdtry", lambda: 50.0)
    b = sr.bilanco(_hesap, lambda s: {"BNBUSDT": 2000.0}.get(s, 0.0))
    d = {r["varlik"]: r for r in b["satirlar"]}
    assert d["TRY"]["deger_try"] == 100
    assert d["BNB"]["deger_try"] == 10000.0
    assert b["toplam_try"] == 10100.0  # fiyatı bilinmeyen XLM dahil değil
    assert "XLM" in b["bilinmeyen_fiyat"]


def test_plan_parcali_ve_maliyetli(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    b = {"toplam_try": 900.0, "satirlar": [], "bilinmeyen_fiyat": []}
    probs = {"BTCUSDT": 0.65, "ETHUSDT": 0.60, "SOLUSDT": 0.50}
    r = sr.plan(b, probs, slices=3, min_prob=0.56, cost_pct=0.5)
    assert r["ran"] is True and len(r["hedefler"]) == 2
    assert r["hedefler"][0]["sembol"] == "BTCUSDT"
    assert all(h["hedef_try"] <= 900 * 0.25 for h in r["hedefler"])
    assert all(h["maliyet_try"] > 0 for h in r["hedefler"])
    assert r["order_sent"] is False and r["verdict"] == "NO-GO"


def test_no_probability_no_plan_and_gate(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False})
    b = {"toplam_try": 900.0, "satirlar": []}
    r = sr.plan(b, {"BTCUSDT": 0.40}, min_prob=0.56)
    assert r["ran"] is False and "olasılık" in r["reason"]
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert sr.plan(b, {"BTCUSDT": 0.9})["ran"] is False


def test_backtest_measures_rotation_vs_hodl(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False})
    seri = {s: [100 + i * 0.05 for i in range(600)]
            for s in ("A", "B", "C")}
    r = sr.backtest(seri, cost_pct=0.5, slices=2, rebalance=24, window=400)
    assert r["ran"] is True and r["degisim"] >= 0
    assert "net_pct" in r and "hodl_pct" in r and "fark_pct" in r
    assert r["order_sent"] is False and r["verdict"] == "NO-GO"


def test_page_registered():
    nav = (sr.ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/sermaye_rotasyonu.py" in nav
