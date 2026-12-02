# -*- coding: utf-8 -*-
"""::DEV236 — kullanıcı koşullu kuralları; sinyal var, otomatik emir yok."""
from __future__ import annotations

import json

from ui import kullanici_kurallari as kk, order_gate


def _isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(kk, "_klasor", lambda user: tmp_path)


def test_add_list_toggle_delete(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    r = kk.ekle("u", symbol="BTC_TRY", condition_type="price_below",
                value=3000000, action="AL", one_shot=True)
    assert r["ok"] is True
    rules = kk.listele("u")
    assert len(rules) == 1 and rules[0]["enabled"] is True
    rid = rules[0]["id"]
    assert kk.guncelle("u", rid, enabled=False)["ok"] is True
    assert kk.listele("u")[0]["enabled"] is False
    assert kk.sil("u", rid)["ok"] is True
    assert kk.listele("u") == []


def test_price_condition_and_one_shot(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    kk.ekle("u", symbol="BTC_TRY", condition_type="price_below",
            value=100, action="AL", one_shot=True, notify=False)
    first = kk.degerlendir("u", prices={"BTC_TRY": 95.0})
    assert len(first) == 1 and first[0]["order_sent"] is False
    assert first[0]["verdict"] == "NO-GO"
    again = kk.degerlendir("u", prices={"BTC_TRY": 90.0})
    assert again == []  # tek seferlik
    assert len(kk.gecmis("u")) == 1


def test_probability_and_forecast_conditions(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    kk.ekle("u", symbol="ETH_TRY", condition_type="prob_above",
            value=60, action="BEKLE", notify=False)
    kk.ekle("u", symbol="XRP_TRY", condition_type="forecast",
            value=49, action="SAT", notify=False)
    out = kk.degerlendir(
        "u", prices={"ETH_TRY": 10.0, "XRP_TRY": 2.0},
        probabilities={"ETH_TRY": 0.65}, forecasts={"XRP_TRY": "SAT"})
    assert {r["symbol"] for r in out} == {"ETH_TRY", "XRP_TRY"}


def test_gate_open_blocks(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    kk.ekle("u", symbol="BTC_TRY", condition_type="price_below",
            value=100, action="AL")
    assert kk.degerlendir("u", prices={"BTC_TRY": 1.0}) == []


def test_page_registered_and_no_auto_order():
    text = (kk.ROOT / "ui" / "kullanici_kurallari.py").read_text(encoding="utf-8")
    assert '"order_sent": False' in text and '"verdict": "NO-GO"' in text
    nav = (kk.ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/kurallarim.py" in nav
