# -*- coding: utf-8 -*-
"""::DEV242 — tüm coin kataloğunun gerçek veriyle taranması."""
from __future__ import annotations

import math

from ui import kapsamli_tarama as kt, order_gate


def _fetch(symbol, interval="1h", total=200):
    # 120 bar: yarısı düşüş, yarısı yükseliş (deterministik, ağ yok).
    return [[0, 0, 0, 0, str(100 + 8 * math.sin(i / 6)), "5000"]
            for i in range(120)]


def test_scan_reads_all_and_flags_low_volume(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    r = kt.tara(semboller=["BTC_TRY", "ADA_TRY", "PEPE_TRY"],
                workers=2, fetch=_fetch)
    assert r["ran"] is True and r["taranan"] == 3 and r["okunan"] == 3
    assert r["order_sent"] is False and r["verdict"] == "NO-GO"
    assert all("uygun" in x and "dusuk_hacim" in x for x in r["uygun"])


def test_buyability_formula():
    yuksek = kt.alinabilirlik(olasilik_pct=70, atr_pct=4,
                              likidite_usd=1_000_000, degisim24=2,
                              cost_pct=0.5)
    dusuk = kt.alinabilirlik(olasilik_pct=52, atr_pct=0.5,
                             likidite_usd=1000, degisim24=0,
                             cost_pct=0.5)
    assert yuksek["puan"] > dusuk["puan"]
    assert 0 <= yuksek["puan"] <= 100
    assert kt.alinabilirlik(olasilik_pct=None, atr_pct=1,
                            likidite_usd=1, degisim24=0,
                            cost_pct=0.5)["puan"] == 0


def test_gate_open_blocks(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert kt.tara(semboller=["BTC_TRY"], fetch=_fetch)["ran"] is False


def test_page_registered():
    nav = (kt.ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/kapsamli_tarama.py" in nav
