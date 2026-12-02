"""Cihaz aynası testleri — salt okunur, canlı emir YOK."""

from __future__ import annotations

import json

import pytest

from ui import session_mirror as sm


@pytest.fixture(autouse=True)
def _isolated_mirror_files(tmp_path, monkeypatch):
    """Testler üretim users/ dosyalarına yazmasın — canlı Streamlit ile kilitlenme."""
    monkeypatch.setattr(sm, "COMMANDS", tmp_path / "commands.json")
    monkeypatch.setattr(sm, "EVENTS", tmp_path / "events.jsonl")
    (tmp_path / "commands.json").write_text(json.dumps({"commands": []}), encoding="utf-8")
    (tmp_path / "events.jsonl").write_text("", encoding="utf-8")


def test_device_from_query():
    assert sm.device_from_query("mobil") == sm.DEVICE_MOBILE
    assert sm.device_from_query("android") == sm.DEVICE_MOBILE
    assert sm.device_from_query("masaustu") == sm.DEVICE_DESKTOP
    assert sm.device_from_query("") == ""


def test_session_device_default():
    assert sm.session_device("mobil") == sm.DEVICE_MOBILE
    assert sm.session_device("") == sm.DEVICE_DESKTOP


def test_log_and_read_events():
    e = sm.log_event(sm.DEVICE_MOBILE, "navigate", "ANA PANEL")
    assert e["device"] == sm.DEVICE_MOBILE and e["action"] == "navigate"
    events = sm.read_events(10)
    assert any(x["id"] == e["id"] for x in events)
    assert sm.read_events(5, since_ts=9e12) == []


def test_command_flow():
    out = sm.send_command(sm.DEVICE_MOBILE, sm.DEVICE_DESKTOP, "navigate", "KÂR MERKEZİ")
    assert out["ok"] is True
    pending = sm.poll_commands(sm.DEVICE_DESKTOP)
    assert any(c["id"] == out["command"]["id"] for c in pending)
    assert sm.mark_done(out["command"]["id"]) is True
    assert not any(c["id"] == out["command"]["id"] for c in sm.poll_commands(sm.DEVICE_DESKTOP))


def test_auto_acknowledge():
    sm.send_command(sm.DEVICE_DESKTOP, sm.DEVICE_MOBILE, "status_request", "test")
    out = sm.auto_acknowledge(sm.DEVICE_MOBILE)
    assert out["ok"] is True
    assert out["acknowledged"] >= 0
    assert all(c["status"] != "pending" for c in sm.poll_commands(sm.DEVICE_MOBILE))


def test_apply_command_idempotent_and_timeout():
    out = sm.send_command(sm.DEVICE_MOBILE, sm.DEVICE_DESKTOP, "navigate", "ANA PANEL")
    cmd = out["command"]
    r1 = sm.apply_command(cmd)
    stored = next(c for c in sm.all_commands() if c.get("id") == cmd["id"])
    r2 = sm.apply_command(stored)
    assert r1["applied"] is True
    assert r2["applied"] is False and "zaten" in r2["reason"]
    old = {**cmd, "id": "timeout-test", "ts": 1.0, "status": "pending"}
    r3 = sm.apply_command(old)
    assert r3["timeout"] is True and r3["applied"] is False


def test_command_guard():
    assert sm.send_command("A", "B", "place_order")["ok"] is False
    assert sm.send_command("A", "A", "navigate")["ok"] is False


def test_mirror_state():
    state = sm.mirror_state(sm.DEVICE_MOBILE, 5)
    assert state["ok"] is True and state["other"] == sm.DEVICE_DESKTOP
    assert state["live_allowed"] is False
