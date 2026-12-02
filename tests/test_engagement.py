"""Katılım ölçümü testleri — canlı YOK."""

from __future__ import annotations

from ui import engagement as eg


def test_record_summary(tmp_path, monkeypatch):
    p = tmp_path / "eng.jsonl"
    monkeypatch.setattr(eg, "ENGAGEMENT_PATH", p)
    assert eg.record_view("u", "hac")["ok"] is True
    eg.record_view("u", "hac")
    eg.record_view("u", "maliyet")
    s = eg.summary(["hac", "maliyet", "pbo"])
    assert s["total_views"] == 3 and s["unique_controls"] == 2
    assert s["never_viewed"] == ["pbo"]
    assert s["top"][0]["control"] == "hac"
    assert eg.record_view("u", "")["ok"] is False


def test_audit_never_go(tmp_path, monkeypatch):
    monkeypatch.setattr(eg, "ENGAGEMENT_PATH", tmp_path / "e.jsonl")
    a = eg.audit(["x"])
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
