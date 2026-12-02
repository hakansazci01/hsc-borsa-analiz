"""Geri bildirim döngüsü testleri — canlı YOK."""

from __future__ import annotations

from ui import feedback_loop as fl


def test_submit_and_read(tmp_path, monkeypatch):
    p = tmp_path / "feedback.jsonl"
    monkeypatch.setattr(fl, "FEEDBACK_PATH", p)
    r = fl.submit("hakan", "maliyet_rejimi", 1, "anlamadım")
    assert r["ok"] is True and r["live_allowed"] is False
    rows = fl.read()
    assert len(rows) == 1 and rows[0]["rating"] == 1
    assert fl.submit("hakan", "x", 9)["ok"] is False
    assert fl.submit("hakan", "", 3)["ok"] is False


def test_ranking_and_audit(tmp_path, monkeypatch):
    p = tmp_path / "feedback.jsonl"
    monkeypatch.setattr(fl, "FEEDBACK_PATH", p)
    fl.submit("a", "maliyet", 1)
    fl.submit("b", "maliyet", 2)
    fl.submit("c", "edge", 5)
    r = fl.confusion_ranking()
    assert r["ranking"][0]["control"] == "maliyet"
    a = fl.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["top"] == "maliyet" and a["live_allowed"] is False
