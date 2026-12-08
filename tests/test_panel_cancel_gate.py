"""P0-4 — PANEL İPTAL YOLU: kill-switch/HALT iptali engellemez (tek kapı).

Panelin ve emir motorlarının kullandığı iptal yolu ``ui.tr_scalper.cancel_order``.
Eskiden burada ``order_gate.trip_reason()`` ve
``order_gate.guard("POST", CANCEL_PATH)`` iptali de RED ediyordu; yani acil
durumda ekrandaki/motordaki iptal çalışmıyordu. Artık iki yol (panel ve
``order_gateway.cancel``) AYNI minimal kapıdan (``cancel_gate``) geçer.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest


@pytest.fixture()
def panel(monkeypatch):
    """Panel iptal yolu izolasyonu — hiçbir ağ çağrısı yapılmaz."""
    from ui import binance_tr_bot as b
    from ui import order_gate
    from ui import order_integrity as oi
    from ui import tr_scalper as ts

    calls: list[dict[str, Any]] = []

    def fake_request(path, params=None, **kw):
        calls.append({"path": path, "params": dict(params or {}), "kw": kw})
        return True, {"code": 0, "data": {"orderId": 42}}

    monkeypatch.setattr(b, "_request", fake_request)
    monkeypatch.setattr(b, "configured", lambda: True)
    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: True)
    monkeypatch.setattr(order_gate, "user_order_context", lambda: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    return ts, calls


def _emergency(monkeypatch) -> None:
    """Kill-switch aktif: eski kodun iptali kestiği durum."""
    from ui import kill_switch
    from ui import order_gate

    monkeypatch.setattr(kill_switch, "is_active", lambda: True)
    monkeypatch.setattr(order_gate, "trip_reason", lambda: "kill_switch")


# (a) Kill-switch aktifken PANEL iptali başarılı + borsaya imzalı iptal isteği.
def test_panel_cancel_works_while_kill_switch_active(panel, monkeypatch) -> None:
    ts, calls = panel
    _emergency(monkeypatch)

    res = ts.cancel_order(order_id=98765)

    assert res["ok"] is True
    assert res["status"] == "CANCELLED"
    assert len(calls) == 1
    from ui import order_gateway as og

    assert calls[0]["path"] == og.CANCEL_PATH
    assert calls[0]["params"] == {"orderId": 98765}  # sahte sembol/miktar/fiyat yok
    assert calls[0]["kw"].get("signed") is True


def test_panel_cancel_uses_documented_client_id_key(panel, monkeypatch) -> None:
    ts, calls = panel
    _emergency(monkeypatch)

    res = ts.cancel_order(client_id="cid-panel")

    assert res["ok"] is True
    assert calls[0]["params"] == {"clientId": "cid-panel"}


# (b) Aynı durumda yeni emir gönderimi HÂLÂ RED — ağa hiç çıkılmaz.
def test_panel_new_order_still_rejected_while_kill_switch_active(panel,
                                                                monkeypatch) -> None:
    ts, calls = panel
    _emergency(monkeypatch)

    res = ts._order("BTC_TRY", 0, 0.001, price_limit=100.0)

    assert res["ok"] is False
    assert "kill_switch" in str(res.get("reason") or "")
    assert calls == []


# (c) Geçersiz emir kimliği → ret + gerekçe logu + denetim kaydı.
def test_panel_cancel_invalid_id_rejected_logged_and_audited(panel, monkeypatch,
                                                             caplog) -> None:
    ts, calls = panel
    _emergency(monkeypatch)
    caplog.set_level(logging.WARNING, logger="ui.order_gateway")
    from ui import audit_log

    events: list[tuple[str, str, dict[str, Any]]] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda user, etype, payload: events.append(
                            (user, etype, dict(payload))) or True)

    res = ts.cancel_order()

    assert res["ok"] is False
    assert res["reason_code"] == "invalid_order_id"
    assert res.get("reason") == "invalid_order_id"  # eski çağrıcı sözleşmesi
    assert calls == []
    assert any("İPTAL REDDEDİLDİ" in rec.getMessage() for rec in caplog.records)
    cancel_events = [e for e in events if e[1] == "ORDER_GATEWAY_CANCEL"]
    assert len(cancel_events) == 1
    assert cancel_events[0][2]["result"] == "REJECTED"
    assert cancel_events[0][2]["decision"] == "ORDER_GATEWAY_CANCEL"
    assert cancel_events[0][2]["reason_code"] == "invalid_order_id"


# (d) Paper modda iptal ESKİSİ GİBİ kapalı.
def test_panel_cancel_blocked_in_paper_only_mode(panel, monkeypatch) -> None:
    ts, calls = panel
    _emergency(monkeypatch)
    from ui import order_gate

    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: False)

    res = ts.cancel_order(order_id=1)

    assert res["ok"] is False
    assert res["reason_code"] == "paper_only"
    assert res.get("reason") == "paper_only"
    assert calls == []


# (d2) Kullanıcı onaylı tek emir bağlamı paper modda yetki sayılır (eski davranış).
def test_panel_cancel_allowed_with_user_consent_in_paper_mode(panel,
                                                              monkeypatch) -> None:
    ts, calls = panel
    _emergency(monkeypatch)
    from ui import order_gate

    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: False)
    monkeypatch.setattr(order_gate, "user_order_context",
                        lambda: {"symbol": "BTC_TRY", "expires": 9e18})

    res = ts.cancel_order(order_id=5)

    assert res["ok"] is True
    assert calls[0]["params"] == {"orderId": 5}


# (e) Kopya kapı kalmadı: panel yolu order_gateway.cancel'a delege eder.
def test_panel_cancel_delegates_to_single_gateway(panel, monkeypatch) -> None:
    ts, _calls = panel
    from ui import order_gateway as og

    seen: list[dict[str, Any]] = []

    def fake_cancel(order_id=None, *, client_order_id=None, **kw):
        seen.append({"order_id": order_id, "client_order_id": client_order_id})
        return {"ok": True, "status": "CANCELLED", "data": {}}

    monkeypatch.setattr(og, "cancel", fake_cancel)

    ts.cancel_order(order_id=11, client_id="cid-11")

    assert seen == [{"order_id": 11, "client_order_id": "cid-11"}]
