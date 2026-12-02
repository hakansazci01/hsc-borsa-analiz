"""Çökme raporu testleri — canlı YOK."""

from __future__ import annotations

from ui import crash_report as cr


def test_record_and_read(tmp_path, monkeypatch):
    p = tmp_path / "crash.jsonl"
    monkeypatch.setattr(cr, "CRASH_PATH", p)
    r = cr.record_crash("blok2", "KeyError 'x'", "trace")
    assert r["ok"] is True and r["live_allowed"] is False
    rows = cr.read_crashes()
    assert len(rows) == 1 and rows[0]["control"] == "blok2"
    assert cr.record_crash("", "x")["ok"] is False


def test_recurrence_and_audit(tmp_path, monkeypatch):
    p = tmp_path / "crash.jsonl"
    monkeypatch.setattr(cr, "CRASH_PATH", p)
    cr.record_crash("blok2", "e1")
    cr.record_crash("blok2", "e2")
    cr.record_crash("blok1", "e3")
    r = cr.recurrence()
    assert r["ranking"][0]["control"] == "blok2" and r["repeated"] == 1
    a = cr.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["top"] == "blok2" and a["live_allowed"] is False
