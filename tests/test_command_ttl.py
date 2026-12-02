"""Meta ::DEV9 + Gemini — bayat komut TTL + replay guard testleri.

Canlı emir YOK: bayat/duplicate komut yan etki OLUŞTURMADAN reddedilir.
"""
from __future__ import annotations

import time

import pytest

from backend.app.core.command_ttl import (
    DEFAULT_TTL_SEC, CommandReplayGuard, age_sec, parse_epoch, ttl_check,
)


@pytest.fixture(autouse=True)
def _isolate_ws_globals(monkeypatch):
    """WS testleri global tracker'a olay yazmasın — diğer testler etkilenmesin."""
    import backend.app.main as m
    from backend.app.core.protocol import SequenceTracker

    monkeypatch.setattr(m, "_tracker", SequenceTracker())
    monkeypatch.setattr(m, "_REPLAY_GUARD", CommandReplayGuard())
    monkeypatch.setattr(m, "_CONNECTIONS", {})
    monkeypatch.setattr(m, "_CONNECTED", {})


def test_parse_epoch_and_age():
    now = 2_000_000_000.0
    assert parse_epoch("2020-01-01T00:00:00Z") is not None
    assert age_sec({"ts": "2020-01-01T00:00:00Z"}, now=now) > 0
    assert age_sec({"queued_at": "2020-01-01T00:00:00Z"}, now=now) > 0
    assert age_sec({"action": "navigate"}, now=now) is None  # damga yok → taze


def test_ttl_check_expired_and_fresh():
    now = 2_000_000_000.0
    fresh = ttl_check({"queued_epoch": (now - 10) * 1e6}, now=now)
    assert fresh["ok"] is True and fresh["expired"] is False
    assert fresh["ttl_sec"] == DEFAULT_TTL_SEC and fresh["live_allowed"] is False
    stale = ttl_check({"queued_epoch": (now - 9999) * 1e6}, now=now)
    assert stale["ok"] is False and stale["expired"] is True
    assert stale["reason"] == "bayat_komut"


@pytest.mark.asyncio
async def test_replay_guard_duplicate_and_expired():
    g = CommandReplayGuard()
    now = time.time()
    msg = {"client_order_id": "DEV9-TEST-1", "queued_epoch": (now - 5) * 1e6}
    first = await g.guard(msg, now=now)
    assert first["accepted"] is True and first["duplicate"] is False
    second = await g.guard(msg, now=now + 1)
    assert second["ok"] is False and second["duplicate"] is True
    stale = await g.guard({"client_order_id": "DEV9-TEST-2",
                           "queued_epoch": (now - 9999) * 1e6}, now=now)
    assert stale["ok"] is False and stale["expired"] is True
    nokey = await g.guard({"action": "navigate"}, now=now)
    assert nokey["accepted"] is True  # geriye uyumluluk


def test_ws_rejects_expired_without_side_effect():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        with c.websocket_connect("/ws/seq?device=mobil") as ws:
            for _ in range(c.get("/state").json()["events"]):
                ws.receive_json()
            ws.send_json({"type": "command", "seq": 1,
                          "action": "navigate", "target": "/ana_panel",
                          "queued_epoch": (time.time() - 9999) * 1e6})
            r = ws.receive_json()
            assert r["type"] == "ack" and r["status"] == "rejected"
            assert r["effect"] == "bayat_komut" and r["live_allowed"] is False


def test_ws_rejects_duplicate_order_id():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    key = "DEV9-WS-DUP-" + str(time.time_ns())
    with TestClient(app) as c:
        with c.websocket_connect("/ws/seq?device=mobil") as ws:
            for _ in range(c.get("/state").json()["events"]):
                ws.receive_json()
            payload = {"type": "command", "action": "status_request",
                       "target": "NO-GO", "client_order_id": key}
            ws.send_json(payload)
            assert ws.receive_json()["type"] == "broadcast"
            assert ws.receive_json()["status"] == "done"
            ws.send_json(payload)  # aynı id → yan etki YOK
            r = ws.receive_json()
            assert r["type"] == "ack" and r["status"] == "rejected"
            assert r["effect"] == "duplicate_client_order_id"
