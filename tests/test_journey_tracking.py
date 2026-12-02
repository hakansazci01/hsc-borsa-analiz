"""Kullanıcı yolculuğu testleri — canlı YOK."""

from __future__ import annotations

from ui import journey_tracking as jt


def test_record_funnel(tmp_path, monkeypatch):
    p = tmp_path / "journey.jsonl"
    monkeypatch.setattr(jt, "JOURNEY_PATH", p)
    assert jt.record_step("u", "giris")["ok"] is True
    jt.record_step("u", "giris")
    jt.record_step("u", "ana_panel")
    jt.record_step("u", "")
    assert len(jt.read_steps()) == 3
    f = jt.funnel()
    assert f["rows"][0]["visits"] == 2 and f["rows"][1]["visits"] == 1
    assert f["worst_dropoff_step"] in jt.STEPS


def test_audit_never_go(tmp_path, monkeypatch):
    monkeypatch.setattr(jt, "JOURNEY_PATH", tmp_path / "j.jsonl")
    a = jt.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
