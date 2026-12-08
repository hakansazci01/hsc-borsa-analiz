"""Anayasa v1.0 ADIM 1 — FastAPI iskeleti testleri. Canlı emir YOK."""

from __future__ import annotations

import asyncio
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from backend.app.core import config
from backend.app.db import connections
from backend.app.main import app

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


def test_health_ok_and_paper_only():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["status"] == "ok"
    assert body["paper_only"] is True and body["live_allowed"] is False


def test_websocket_echo():
    with client.websocket_connect("/ws") as ws:
        ws.send_text("ping-19")
        data = ws.receive_json()
    assert data["type"] == "echo" and data["data"] == "ping-19"
    assert data["live_allowed"] is False


def test_config_never_leaks_secret(monkeypatch):
    monkeypatch.setenv("TIMESCALE_DSN", "postgresql://hsc:SUPERSECRET@db:5432/hsc")
    monkeypatch.setenv("REDIS_URL", "redis://:REDISPASS@redis:6379/0")
    s = config.get_settings()
    summary = config.safe_summary(s)
    assert summary["timescale_configured"] is True
    assert summary["redis_configured"] is True
    assert summary["paper_only"] is True and summary["live_allowed"] is False
    assert "SUPERSECRET" not in str(summary) and "REDISPASS" not in str(summary)


def test_ping_fail_closed(monkeypatch):
    import sys
    import types

    def boom(*_args, **_kwargs):
        raise ConnectionError("no service")

    # asyncpg fonksiyon icinde import ediliyor -> modul uzerinden degil
    # sys.modules uzerinden taklit enjekte et (farkli yontem).
    fake = types.ModuleType("asyncpg")
    fake.connect = boom
    monkeypatch.setitem(sys.modules, "asyncpg", fake)
    assert asyncio.run(connections.ping_timescale("postgresql://x/y")) is False
    assert asyncio.run(connections.ping_timescale("")) is False


def test_compose_and_lockfile():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    assert set(compose["services"]) == {"api", "streamlit", "timescaledb", "redis", "worker"}
    lines = [x.strip() for x in (ROOT / "requirements.lock.txt").read_text(
        encoding="utf-8").splitlines() if x.strip() and not x.strip().startswith("#")]
    assert len(lines) > 50
    assert all("==" in x and ">=" not in x for x in lines)
