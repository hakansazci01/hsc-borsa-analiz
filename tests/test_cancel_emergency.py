"""P0-3 — ACİL DURUM İPTALİ: kill-switch/HALT iptali engellemez.

Eski kod ``cancel()`` içinde SAHTE bir emirle (``BTC_TRY``, qty=1, price=1)
``guard_order`` çağırıyordu; kill-switch/HALT aktifken ya da LIVE+ARMED kapalıyken
iptal de RED alıyordu. Bu dosya, iptalin risk AZALTAN işlem olarak serbest
kaldığını ve YENİ emir gönderiminin kilitli kaldığını birlikte doğrular.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest

PHRASE = "CANLI-EMIR-ONAYLIYORUM"


@pytest.fixture()
def env(monkeypatch):
    """Gateway + borsa + denetim izolasyonu; hiçbir ağ çağrısı yapılmaz."""
    from ui import binance_tr_bot as b
    from ui import order_gate
    from ui import order_gateway as og
    from ui import order_integrity as oi

    calls: list[dict[str, Any]] = []

    def fake_request(path, params=None, **kw):
        calls.append({"path": path, "params": dict(params or {}), "kw": kw})
        return True, {"code": 0, "data": {"orderId": 42}}

    monkeypatch.setattr(b, "_request", fake_request)
    monkeypatch.setattr(b, "configured", lambda: True)
    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: True)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    monkeypatch.setattr(oi, "intent_id", lambda *a, **k: "intent-test")
    monkeypatch.setattr(oi, "client_order_id", lambda intent: "cid-test")
    return og, calls


def _kill_switch_on(monkeypatch) -> None:
    from ui import kill_switch

    monkeypatch.setattr(kill_switch, "is_active", lambda: True)


def _live_limits() -> dict[str, Any]:
    return {
        "live": True, "armed": True, "approval_phrase": PHRASE,
        "symbol_whitelist": ["BTC_TRY"], "max_notional_try": 50.0,
        "max_qty": 1_000_000, "price_collar_pct": 1.0, "data_max_age_sec": 10,
        "max_open_positions": 1, "max_exposure_pct": 20.0,
        "max_orders_per_minute": 5, "min_seconds_between_orders": 1.0,
        "session_start": "00:00", "session_end": "23:59",
    }


# (a) Kill-switch aktifken iptal ÇALIŞIR ve borsaya iptal isteği gider.
def test_cancel_works_while_kill_switch_active(env, monkeypatch) -> None:
    og, calls = env
    _kill_switch_on(monkeypatch)

    def _fake_guard(*a, **k):
        raise AssertionError("iptal, emir ön-kontrolü (guard_order) çağırmamalı")

    monkeypatch.setattr(og, "guard_order", _fake_guard)

    res = og.cancel(order_id=12345, symbol="BTC_TRY")

    assert res["ok"] is True
    assert res["status"] == "CANCELLED"
    assert len(calls) == 1
    assert calls[0]["path"] == og.CANCEL_PATH
    # İptal edilecek emrin KENDİ bilgisi kullanılır; uydurma sembol/miktar/fiyat yok.
    assert calls[0]["params"] == {"orderId": 12345}
    assert calls[0]["kw"].get("signed") is True


# (a2) Aynı durumda clientOrderId ile de iptal edilir.
def test_cancel_works_with_client_order_id_only(env, monkeypatch) -> None:
    og, calls = env
    _kill_switch_on(monkeypatch)

    res = og.cancel(client_order_id="cid-abc", symbol="BTC_TRY")

    assert res["ok"] is True
    # Binance TR iptal parametresi resmi apidocs'a göre `clientId`.
    assert calls[0]["params"] == {"clientId": "cid-abc"}


# (b) Kritik ayrım: iptal serbest, YENİ emir hâlâ kilitli.
def test_submit_still_rejected_while_kill_switch_active(env, monkeypatch) -> None:
    og, calls = env
    _kill_switch_on(monkeypatch)
    monkeypatch.setattr(og, "limits", _live_limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    from ui import gate_alerts

    monkeypatch.setattr(gate_alerts, "record_if_new", lambda *a, **k: None)

    res = og.submit("BTC_TRY", "BUY", 0.001, price=100.0,
                    reference_price=100.0, reference_age_sec=1,
                    session_armed=True, phrase=PHRASE)

    assert res["ok"] is False
    assert res["status"] == "REJECTED"
    assert res["reason_code"] == "kill_switch"
    assert calls == []  # ağa hiç çıkılmadı


# (c) Geçersiz/boş emir kimliğinde iptal RED + gerekçe loglanır.
@pytest.mark.parametrize("order_id,client_id", [
    (None, None), ("", None), (0, None), ("abc", None), (None, "  "),
])
def test_cancel_rejects_invalid_order_id_and_logs(env, monkeypatch, caplog,
                                                  order_id, client_id) -> None:
    og, calls = env
    _kill_switch_on(monkeypatch)
    caplog.set_level(logging.WARNING, logger="ui.order_gateway")

    res = og.cancel(order_id=order_id, client_order_id=client_id, symbol="BTC_TRY")

    assert res["ok"] is False
    assert res["status"] == "REJECTED"
    assert res["reason_code"] == "invalid_order_id"
    assert calls == []
    assert any("İPTAL REDDEDİLDİ" in rec.getMessage() for rec in caplog.records)


# (c2) Paper-only kilidi iptal için de geçerli (gerçek para yetkisi yoksa ağa çıkmaz).
def test_cancel_blocked_in_paper_only_mode(env, monkeypatch) -> None:
    og, calls = env
    _kill_switch_on(monkeypatch)
    from ui import order_gate

    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: False)

    res = og.cancel(order_id=1, symbol="BTC_TRY")

    assert res["ok"] is False
    assert res["reason_code"] == "paper_only"
    assert calls == []


# (d) İptal sırasında audit/denetim kaydı yazılır; emir ID denetime girmez.
def test_cancel_writes_audit_record(env, monkeypatch) -> None:
    og, _calls = env
    _kill_switch_on(monkeypatch)
    from ui import audit_log

    events: list[tuple[str, str, dict[str, Any]]] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda user, etype, payload: events.append(
                            (user, etype, dict(payload))) or True)

    og.cancel(order_id=777, symbol="BTC_TRY")

    assert [e[1] for e in events] == ["ORDER_GATEWAY_CANCEL",
                                      "ORDER_GATEWAY_CANCEL"]
    assert events[0][2]["result"] == "REQUESTED"
    assert events[-1][2]["result"] == "CANCELLED"
    assert events[-1][2]["decision"] == "ORDER_GATEWAY_CANCEL"
    assert "777" not in repr(events)  # HARD RULE: emir ID loglanmaz
