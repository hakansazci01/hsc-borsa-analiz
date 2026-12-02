"""Aktivite ibaresi testleri — canlı emir YOK."""
from __future__ import annotations

from ui import agent_status as ag


def test_status_running_then_idle(monkeypatch, tmp_path):
    monkeypatch.setattr(ag, "ACTIVITY", tmp_path / "akt.jsonl")
    r = ag.log("test_adim", "detay")
    assert r["live_allowed"] is False
    s = ag.status(now=r["ts"] + 5)
    assert s["state"] == ag.RUNNING and s["action"] == "test_adim"
    s2 = ag.status(now=r["ts"] + ag.STALE_AFTER_SEC + 10)
    assert s2["state"] == ag.IDLE


def test_badge_and_audit(monkeypatch, tmp_path):
    monkeypatch.setattr(ag, "ACTIVITY", tmp_path / "yok.jsonl")
    assert ag.IDLE in ag.badge()
    assert ag.audit()["verdict"] == "NO-GO"
    ag.log("ikinci_adim")
    assert ag.RUNNING in ag.badge()
