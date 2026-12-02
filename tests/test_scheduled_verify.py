"""Zamanlanmış doğrulama testleri — canlı YOK."""

from __future__ import annotations

from ui import scheduled_verify as sv


def test_health_and_locks():
    h = sv.app_health("http://127.0.0.1:1/health")
    assert h["ok"] is False and h["healthy"] is False
    l = sv.config_locks()
    assert l["ok"] is True and l["paper_only"] is True
    assert l["locked"] is True


def test_daily_check_and_status(tmp_path, monkeypatch):
    p = tmp_path / "verify.jsonl"
    monkeypatch.setattr(sv, "REPORT_PATH", p)
    r = sv.daily_check()
    assert r["ok"] is True and r["record"]["live_allowed"] is False
    rows = sv.read_reports()
    assert len(rows) == 1
    s = sv.status()
    assert s["runs"] == 1 and s["due"] is False
    a = sv.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
