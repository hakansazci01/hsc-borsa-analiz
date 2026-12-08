"""P0-5 — SAAT KAYMASI ACİL İPTALİ ENGELLEMEZ.

`_request` içindeki `_CLOCK_BLOCKED` kapısı, `gateway_approved` atlamasından
SONRA çalıştığı için iptal de takılıyordu: saat kayması varken acil iptal ağa
hiç çıkmıyor, `order_gateway.cancel` bunu `UNKNOWN` diye raporluyordu.
Bu dosya: iptal yolu saat bloğunu aşar, TEK deneme yapar, 429'da HALT
tetiklemez ve istek hiç çıkmadıysa `not_sent` döner.
"""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request
from typing import Any

import pytest


def _http_error(code: int, body: bytes = b"",
                headers: dict[str, str] | None = None) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "https://www.binance.tr/open/v1/test", code, "HTTP error",
        headers or {}, io.BytesIO(body),
    )


def _ok(payload: Any) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode())


@pytest.fixture()
def clock_blocked(monkeypatch):
    """Saat kayması aktif + ağ sahte; sır dosyası okunmaz."""
    from ui import binance_tr_bot as b
    from ui import order_gate

    monkeypatch.setattr(b, "configured", lambda: True)
    monkeypatch.setattr(b, "get", lambda section, key: "dummy")
    monkeypatch.setattr(b, "_trading_value", lambda key, default: default)
    monkeypatch.setattr(b, "_CLOCK_BLOCKED", True)
    monkeypatch.setattr(order_gate, "guard", lambda method, path: (True, ""))
    monkeypatch.setattr(b.time, "sleep", lambda sec: None)

    calls: list[Any] = []

    def fake_urlopen(req, timeout=None):
        calls.append(req)
        return _ok({"code": 0, "data": {}})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return b, calls


# (a) Saat bloğu açıkken iptal isteği AĞA ÇIKAR ve tek deneme yapılır.
def test_cancel_passes_clock_block_single_attempt(clock_blocked) -> None:
    b, calls = clock_blocked

    ok, data = b._request("/open/v1/orders/cancel", {"orderId": 5},
                          signed=True, method="POST",
                          gateway_approved=True, is_cancel=True)

    assert ok is True and data["code"] == 0
    assert len(calls) == 1, "iptal tek deneme olmalı"
    assert b.clock_blocked() is True  # saat bloğu iptalle DEĞİŞMEZ


# (a2) Path sonundan tanıma (is_cancel verilmese de) çalışır.
def test_cancel_recognised_by_path(clock_blocked) -> None:
    b, calls = clock_blocked

    ok, _data = b._request("/open/v1/orders/cancel/", {"clientId": "c1"},
                           signed=True, method="POST", gateway_approved=True)

    assert ok is True and len(calls) == 1


# (b) Aynı durumda EMİR gönderen POST hâlâ bloklu (ağa çıkmaz).
def test_order_post_still_blocked_when_clock_blocked(clock_blocked) -> None:
    b, calls = clock_blocked

    ok, data = b._request("/open/v1/orders", {"symbol": "BTC_TRY"},
                          signed=True, method="POST", gateway_approved=True)

    assert ok is False
    assert calls == [], "saat bloğu emir gönderimini durdurmalı"
    assert "bloke" in str(data.get("msg"))
    assert data.get("sent") is False


# (b2) GET okumaları eskisi gibi serbest.
def test_get_unaffected_when_clock_blocked(clock_blocked) -> None:
    b, calls = clock_blocked

    ok, _data = b._request("/open/v1/account/spot", signed=True, method="GET")

    assert ok is True and len(calls) == 1


# (c) İstek hiç gönderilemezse sonuç `not_sent` — `UNKNOWN` DEĞİL.
def test_cancel_reports_not_sent_when_request_never_leaves(monkeypatch) -> None:
    from ui import binance_tr_bot as b
    from ui import order_gate
    from ui import order_gateway as og
    from ui import order_integrity as oi
    from ui import audit_log

    monkeypatch.setattr(b, "configured", lambda: True)
    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: True)
    monkeypatch.setattr(order_gate, "user_order_context", lambda: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    # Ağa hiç çıkılmadığını _request'in kendisi bildirir.
    monkeypatch.setattr(b, "_request",
                        lambda *a, **k: (False, {"code": -1, "sent": False,
                                                 "msg": "clock bloke"}))

    events: list[tuple[str, str, dict[str, Any]]] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda user, etype, payload: events.append(
                            (user, etype, dict(payload))) or True)

    res = og.cancel(order_id=31, symbol="BTC_TRY")

    assert res["ok"] is False
    assert res["status"] == "NOT_SENT"
    assert res["reason_code"] == "not_sent"
    assert res["sent"] is False
    cancel_events = [e for e in events if e[1] == "ORDER_GATEWAY_CANCEL"]
    assert cancel_events[-1][2]["result"] == "NOT_SENT"
    assert cancel_events[-1][2]["reason_code"] == "not_sent"
    assert "not_sent" in og.REASON_CODES


# (c2) Belirsiz sonuç (timeout/5xx) hâlâ UNKNOWN olarak raporlanır.
def test_cancel_ambiguous_result_still_unknown(monkeypatch) -> None:
    from ui import binance_tr_bot as b
    from ui import order_gate
    from ui import order_gateway as og
    from ui import order_integrity as oi

    monkeypatch.setattr(b, "configured", lambda: True)
    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: True)
    monkeypatch.setattr(order_gate, "user_order_context", lambda: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    monkeypatch.setattr(b, "_request",
                        lambda *a, **k: (False, "Bağlantı hatası (URLError)"))

    res = og.cancel(order_id=32, symbol="BTC_TRY")

    assert res["status"] == "UNKNOWN"
    assert res["sent"] is True


# (d) -1021 iptal yolunda RETRY YOK: tek HTTP denemesi, saat sorgusu yok.
def test_cancel_1021_no_retry_no_clock_probe(clock_blocked, monkeypatch) -> None:
    b, calls = clock_blocked
    body = json.dumps({"code": -1021, "msg": "timestamp ahead"}).encode()

    def fake_urlopen(req, timeout=None):
        calls.append(req)
        raise _http_error(400, body=body)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    def _boom(*a, **k):
        raise AssertionError("iptal yolunda saat sorgusu/retry yapılmamalı")

    monkeypatch.setattr(b, "clock_synced", _boom)
    monkeypatch.setattr(b, "clock_offset_ms", _boom)

    ok, data = b._request("/open/v1/orders/cancel", {"orderId": 9},
                          signed=True, method="POST",
                          gateway_approved=True, is_cancel=True)

    assert ok is False
    assert len(calls) == 1, "iptal yolunda -1021 retry YOK"
    assert "-1021" in str(data) and "TEK deneme" in str(data)
    assert b.clock_blocked() is True  # iptal denemesi global bloğu değiştirmez


# (d2) 429/HALT: iptal yolu HALT tetiklemez ve retry yapmaz.
def test_cancel_429_does_not_halt_or_retry(clock_blocked, monkeypatch) -> None:
    b, calls = clock_blocked
    from ui import kill_switch

    def fake_urlopen(req, timeout=None):
        calls.append(req)
        raise _http_error(429, body=b"", headers={"Retry-After": "2"})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    halted: list[str] = []
    monkeypatch.setattr(kill_switch, "halt",
                        lambda reason, **k: halted.append(reason) or {})

    ok, data = b._request("/open/v1/orders/cancel", {"orderId": 10},
                          signed=True, method="POST",
                          gateway_approved=True, is_cancel=True)

    assert ok is False
    assert len(calls) == 1
    assert halted == [], "acil iptal HALT tetiklememeli"
    assert "TEK deneme" in str(data)
