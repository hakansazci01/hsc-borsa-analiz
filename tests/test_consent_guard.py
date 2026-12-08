"""F1 — onay zinciri: HMAC token, edge kapısı, tek kullanımlık nonce testleri."""
from __future__ import annotations

import json
import time

import pytest

import ui.consent_guard as cg
import ui.kullanici_emir as ke
import ui.order_gate as og
import ui.otonom_fonlama as of

ACKS = {"self": True}


@pytest.fixture(autouse=True)
def _clear_user_order():
    """Armed tek-emir global'i testler arasında sızmasın (fail-closed izolasyon)."""
    og.clear_user_order()
    yield
    og.clear_user_order()


def _token(**kw):
    base = {"user": "u", "symbol": "BTC_TRY", "side": "BUY", "qty": 1.0,
                "notional": 100.0, "edge_ok": True}
    base.update(kw)
    return cg.issue(**base)


def test_signature_and_field_matching():
    tok = _token()
    assert cg.check(tok, user="u", symbol="BTC_TRY", side="BUY", qty=1.0)
    assert not cg.check(tok, user="baska")
    assert not cg.check(tok, symbol="ETH_TRY")
    assert not cg.check(tok, qty=2.0)
    bozuk = dict(tok)
    bozuk["qty"] = 99.0  # imza artık eşleşmez
    assert not cg.check(bozuk)


def test_expiry_is_fail_closed():
    tok = _token(ttl=-1.0)
    assert not cg.check(tok)
    assert cg.check(_token(ttl=10.0), now=time.time())


def test_buy_requires_edge_or_explicit_override():
    assert not cg.check(_token(edge_ok=False))
    assert cg.check(_token(edge_ok=False, override_reason="KULLANICI_KARARI"))
    assert cg.check(_token(edge_ok=True))
    # Satış (sermaye koruması) edge'e bağlı değildir.
    assert cg.check(_token(side="SELL", edge_ok=False))


def test_nonce_is_single_use_across_processes():
    tok = _token()
    assert cg.consume(tok, reason="test") is True
    assert cg.consume(tok, reason="test") is False
    assert cg.is_consumed(tok) is True


def test_arm_user_order_blocks_buy_without_edge(monkeypatch):
    monkeypatch.setattr(og, "edge_status", lambda: {"go": False, "reasons": ["yok"]})
    ok, why = og.arm_user_order(
        symbol="BTC_TRY", side="BUY", qty=1.0, notional_try=100.0,
        phrase_ok=True, ack_ok=True, user="u")
    assert ok is False and "edge" in why.lower()
    # SAT her zaman geçer (stop/koruma yolu).
    ok2, _ = og.arm_user_order(
        symbol="BTC_TRY", side="SELL", qty=1.0, notional_try=100.0,
        phrase_ok=True, ack_ok=True, user="u")
    assert ok2 is True
    og.clear_user_order()


def test_manual_override_is_explicit_and_recorded(monkeypatch):
    rows = []
    monkeypatch.setattr(og, "edge_status", lambda: {"go": False, "reasons": ["yok"]})
    monkeypatch.setattr(ke, "_write", lambda row: rows.append(row))
    r = ke.arm("u", symbol="BTC_TRY", side="BUY", qty=0.00001,
               price=3000000, phrase=ke.PHRASE, acks=ACKS)
    assert r["ok"] is True
    assert rows and rows[-1].get("edge_override") is True
    assert og.user_order_context()["override_reason"] == "KULLANICI_KARARI"
    og.clear_user_order()


def test_autonomous_buy_is_blocked_without_edge(monkeypatch, tmp_path):
    monkeypatch.setattr(og, "edge_status", lambda: {"go": False, "reasons": ["yok"]})
    p = tmp_path / "onay.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda user: p)
    # Kota + aktif onay düzgün kuruluyor; tek RED nedeni edge kapısı.
    p.write_text(json.dumps(
        {"user": "u", "ts": time.time(), "max_total_try": 100.0, "max_orders": 2,
         "sure_saat": 1.0, "kullanilan": 0, "toplam_try": 0.0, "aktif": True},
        ensure_ascii=False), encoding="utf-8")
    r = ke.place_auto("u", symbol="BTC_TRY", side="BUY",
                      qty=0.00001, price=3000000)
    assert r["ok"] is False and "edge" in str(r["reason"]).lower()


def test_autonomous_buy_passes_with_edge(monkeypatch, tmp_path):
    p = tmp_path / "onay.json"
    monkeypatch.setattr(og, "edge_status", lambda: {"go": True, "reasons": []})
    monkeypatch.setattr(ke, "_auto_yolu", lambda user: p)
    p.write_text(json.dumps(
        {"user": "u", "ts": time.time(), "max_total_try": 100.0, "max_orders": 2,
         "sure_saat": 1.0, "kullanilan": 0, "toplam_try": 0.0, "aktif": True},
        ensure_ascii=False), encoding="utf-8")
    calls = []
    monkeypatch.setattr(
        ke, "place", lambda user, **kw: (calls.append(kw) or {"ok": True,
                       "data": {"code": 0, "data": {
                           "executedQty": str(kw["qty"]),
                           "executedPrice": str(kw["price"])}}}))
    r = ke.place_auto("u", symbol="BTC_TRY", side="BUY",
                      qty=0.00001, price=3000000)
    assert r["ok"] is True and r.get("auto") is True and len(calls) == 1


def test_quota_never_self_renews(monkeypatch):
    called = []
    monkeypatch.setattr(of._ke, "arm_auto", lambda *a, **k: called.append(1))
    monkeypatch.setattr(of._ke, "auto_status", lambda user: {
        "aktif": False, "kalan_emir": 0})
    assert of.ensure_quota("u") is False
    assert called == []
