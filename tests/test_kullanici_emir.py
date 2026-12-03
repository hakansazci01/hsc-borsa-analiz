# -*- coding: utf-8 -*-
"""::DEV233 — kullanıcı onaylı tek emir; varsayılan kapı kapalı kalır."""
from __future__ import annotations

import pytest

from ui import kullanici_emir as ke, order_gate

ACKS = {"net": True, "stats": True, "risk": True, "self": True}


@pytest.fixture(autouse=True)
def _temiz(monkeypatch, tmp_path):
    order_gate.clear_user_order()
    monkeypatch.setattr(ke, "LEDGER", tmp_path / "emirler.jsonl")
    monkeypatch.setattr(ke, "LIMITS_FILE", tmp_path / "limitler.json")
    yield
    order_gate.clear_user_order()


def test_dolum_coz_sifir_fiyati_kabul_etmez(monkeypatch):
    # ::DEV — executedPrice='0' gelince giriş 0 kaydediliyor, stop hesabı bozuluyordu.
    from ui import order_gateway as _gw

    monkeypatch.setattr(_gw, "read_query", lambda *a, **k: (False, {}))
    sonuc = {"data": {"data": {"clientId": "abc", "executedQty": "0.00000000",
                               "executedPrice": "0"}}}
    qty, px = ke._dolum_coz("OPG_TRY", 11.6, 8.55, sonuc)
    assert qty == 11.6 and px == 8.55

    sonuc2 = {"data": {"data": {"executedQty": "11.5", "executedPrice": "8.54"}}}
    assert ke._dolum_coz("OPG_TRY", 11.6, 8.55, sonuc2) == (11.5, 8.54)


def test_wrong_phrase_and_missing_acks_fail():
    r = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.0001, price=3000000,
               phrase="YANLIŞ", acks=ACKS)
    assert r["ok"] is False and r["verdict"] == "NO-GO"
    r = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.0001, price=3000000,
               phrase=ke.PHRASE, acks={"net": True})
    assert r["ok"] is False


def test_notional_limit_and_kill_switch(monkeypatch):
    r = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=1.0, price=3000000,
               phrase=ke.PHRASE, acks=ACKS)
    assert r["ok"] is False and "limit" in r["reason"]
    monkeypatch.setattr(order_gate, "trip_reason", lambda: "KILL_SWITCH")
    r = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.00001, price=3000000,
               phrase=ke.PHRASE, acks=ACKS)
    assert r["ok"] is False


def test_single_use_consent_in_gate():
    armed = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.00001,
                   price=3000000, phrase=ke.PHRASE, acks=ACKS)
    assert armed["ok"] is True
    # Kapı varsayılan olarak kapalı, onay tek emir için geçici açılır.
    assert order_gate.guard("POST", "/open/v1/orders")[0] is True
    assert order_gate.guard("POST", "/open/v1/orders")[0] is False
    assert order_gate.user_order_context() is None


def test_place_requires_matching_consent_and_clears(monkeypatch):
    called = []

    def fake_order(symbol, side, qty, price_limit=None, post_only=False):
        called.append((symbol, side, qty, price_limit))
        return {"ok": True, "reason": "paper test"}

    monkeypatch.setattr("ui.tr_scalper._order", fake_order)
    r = ke.place("u", symbol="BTC_TRY", side="BUY", qty=0.00001)
    assert r["ok"] is False

    ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.00001,
           price=3000000, phrase=ke.PHRASE, acks=ACKS)
    r = ke.place("u", symbol="BTC_TRY", side="BUY", qty=0.00001,
                 price=3000000)
    assert r["ok"] is True and len(called) == 1
    assert order_gate.user_order_context() is None


def test_autonomous_consent_caps_and_expiry(monkeypatch, tmp_path):
    p = tmp_path / "otonom.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda user: p)
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False})
    monkeypatch.setattr(order_gate, "trip_reason", lambda: "")
    assert ke.arm_auto("u", max_total_try=100, max_orders=2,
                       sure_saat=24, ack=False)["ok"] is False
    r = ke.arm_auto("u", max_total_try=100000, max_orders=99,
                    sure_saat=999, ack=True)
    assert r["ok"] is True
    cfg = r["config"]
    assert cfg["max_total_try"] == ke.LIMIT_CAP_TRY and cfg["max_orders"] == 50
    assert cfg["sure_saat"] == 720.0
    stt = ke.auto_status("u")
    assert stt["aktif"] is True and stt["kalan_emir"] == 50
    # Süre dolunca kendiliğinden kapanır.
    monkeypatch.setattr(ke.time, "time", lambda: cfg["ts"] + 721 * 3600)
    assert ke.auto_status("u")["aktif"] is False


def test_auto_place_requires_caps_and_whitelist(monkeypatch, tmp_path):
    p = tmp_path / "otonom.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda user: p)
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False})
    monkeypatch.setattr(order_gate, "trip_reason", lambda: "")
    calls = []
    monkeypatch.setattr(ke, "place", lambda user, **kw: (
        calls.append(kw) or {"ok": True, "reason": "test",
                             "data": {"code": 0, "data": {
                                 "orderId": 1, "executedQty": str(kw["qty"]),
                                 "executedPrice": str(kw["price"])}}}))
    from ui import maker_emir as _mk_test

    monkeypatch.setattr(_mk_test, "STATE", tmp_path / "bekleyen.json")
    ke.arm_auto("u", max_total_try=100, max_orders=1, sure_saat=24, ack=True)
    r1 = ke.place_auto("u", symbol="TREE_TRY", side="BUY", qty=1, price=10)
    assert r1["ok"] is False  # izin listesi dışı
    r2 = ke.place_auto("u", symbol="BTC_TRY", side="BUY", qty=0.001,
                       price=1000)
    assert r2["ok"] is True and r2["auto"] is True and len(calls) == 1
    # ::DEV — maker disiplini: emir deftere yattıysa (executedQty=0) kota
    # DOLUMLA düşer, yerleşimle değil. Bu testte mock anında dolum
    # döndürdüğü için kota düşer; dolmazsa maker_emir yuvası bekler.
    r3 = ke.place_auto("u", symbol="BTC_TRY", side="BUY", qty=0.001,
                       price=1000)
    assert r3["ok"] is False  # emir sayısı doldu (anında dolum mock)
    ke.disarm_auto("u")
    assert ke.auto_status("u")["aktif"] is False


def test_daily_limit(monkeypatch):
    ke.save_limits(max_try=1000, max_daily=1)
    ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.00001, price=3000000,
           phrase=ke.PHRASE, acks=ACKS)
    ke.place("u", symbol="BTC_TRY", side="BUY", qty=0.00001, price=3000000)
    r = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.00001, price=3000000,
               phrase=ke.PHRASE, acks=ACKS)
    assert r["ok"] is False and "limit" in r["reason"]
