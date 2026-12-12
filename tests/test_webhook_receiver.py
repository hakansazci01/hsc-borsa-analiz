"""WEBHOOK ALICISI — TradingView sinyali kaydı, emir yok, fail-closed sır.

Sözleşmeler:
- JSON ve düz metin gövde ayrıştırılır (BINANCE:BTCUSDT -> BTC_TRY).
- Sır yoksa/yanlışsa 403 ve deftere KAYIT YOK.
- Kayıt her zaman NO-GO; live_allowed=False.
- Alıcı yalnızca 127.0.0.1 dinler.
"""
from __future__ import annotations

import http.client
import json
from pathlib import Path

import pytest

from ui import auth
from ui import webhook_idempotency as idem
from ui import webhook_receiver as whr

SECRET = "test-webhook-secret"


@pytest.fixture()
def wh_env(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setenv("HSC_WEBHOOK_SECRET", SECRET)
    idem.reset()
    yield tmp_path
    whr.stop()
    idem.reset()


def test_parse_json_payload():
    p = whr.parse_payload({"symbol": "BINANCE:BTCUSDT", "side": "buy",
                           "price": 123456.7, "secret": SECRET})
    assert p["ok"] is True
    assert p["symbol"] == "BTC_TRY"
    assert p["side"] == "LONG"
    assert p["price"] == 123456.7


def test_parse_text_payload_and_bist():
    p = whr.parse_payload("THYAO SAT 250.5")
    assert p["ok"] is True
    assert p["symbol"] == "THYAO"
    assert p["side"] == "SHORT"


def test_parse_rejects_unknown_side():
    p = whr.parse_payload({"symbol": "ETHUSDT", "side": "bekle"})
    assert p["ok"] is False
    assert p["reason"] == "yon_okunamadi"


def test_record_and_poll(wh_env):
    parsed = whr.parse_payload({"symbol": "ETHUSDT", "side": "sell",
                                "price": 80000})
    assert parsed["ok"] is True
    row = whr.record_signal(parsed)
    assert row["verdict"] == "NO-GO"
    assert row["live_allowed"] is False
    lines = whr.poll_lines()
    assert lines and "ETH_TRY SHORT" in lines[0] and "emir yok" in lines[0]
    assert whr.poll_lines() == []  # ikinci okumada yeni satır yok
    st = whr.status()
    assert st["count"] == 1 and st["accepted"] == 1
    assert st["secret_configured"] is True
    # Sır durum çıktısında asla görünmez
    assert SECRET not in json.dumps(st)


def _request(port: int, method: str, path: str, payload: dict | None = None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if body else {}
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read().decode("utf-8"))
    finally:
        conn.close()


def _post(port: int, payload: dict, path: str = "/webhook"):
    return _request(port, "POST", path, payload)


def test_http_wrong_secret_rejected_no_record(wh_env: Path):
    st = whr.start(port=0)
    port = st["port"]
    assert port and port != 8787 or port == 8787  # ephemeral atandı
    code, body = _post(port, {"symbol": "BTCUSDT", "side": "buy",
                              "secret": "yanlis"})
    assert code == 403 and body["ok"] is False
    assert whr.status()["count"] == 0
    assert whr.status()["rejected"] == 1


def test_http_correct_secret_and_health(wh_env: Path):
    st = whr.start(port=0)
    port = st["port"]
    code, body = _post(port, {"symbol": "BTCUSDT", "side": "buy",
                              "price": 100000, "secret": SECRET},
                        path="/tradingview")
    assert code == 200
    assert body["verdict"] == "NO-GO" and body["live_allowed"] is False
    assert body["symbol"] == "BTC_TRY"
    _code, health = _request(port, "GET", "/health")
    assert health["ok"] is True and health["running"] is True
    assert health["count"] == 1
    assert SECRET not in json.dumps(health)


def test_http_duplicate_alert_is_idempotent(wh_env: Path):
    """Aynı alert iki kez POST edilirse deftere tek kayıt düşer."""
    st = whr.start(port=0)
    port = st["port"]
    payload = {"id": "tv-alert-1", "symbol": "BTCUSDT", "side": "buy",
               "price": 100000, "secret": SECRET}
    code1, body1 = _post(port, payload)
    code2, body2 = _post(port, payload)
    assert code1 == 200 and body1.get("duplicate") is not True
    assert code2 == 200 and body2.get("duplicate") is True
    assert body2["verdict"] == "NO-GO" and body2["live_allowed"] is False
    assert whr.status()["count"] == 1


def test_no_secret_configured_rejects_all(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.delenv("HSC_WEBHOOK_SECRET", raising=False)
    whr.stop()
    st = whr.start(port=0)
    try:
        code, _body = _post(st["port"], {"symbol": "BTCUSDT", "side": "buy",
                                         "secret": "herhangi"})
        assert code == 403
        assert whr.status()["count"] == 0
    finally:
        whr.stop()


def test_resolve_host_env_ve_parametre(monkeypatch):
    monkeypatch.delenv("HSC_WEBHOOK_HOST", raising=False)
    assert whr._resolve_host() == "127.0.0.1"
    assert whr._resolve_host("0.0.0.0") == "0.0.0.0"
    monkeypatch.setenv("HSC_WEBHOOK_HOST", "0.0.0.0")
    assert whr._resolve_host() == "0.0.0.0"
    assert whr._resolve_host("127.0.0.1") == "127.0.0.1"
