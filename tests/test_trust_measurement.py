"""Güven ölçümü testleri — canlı YOK."""

from __future__ import annotations

from ui import trust_measurement as tm


def test_record_read_scores(tmp_path, monkeypatch):
    p = tmp_path / "trust.jsonl"
    monkeypatch.setattr(tm, "TRUST_PATH", p)
    assert tm.record("hakan", "maliyet", 5)["ok"] is True
    tm.record("hakan", "maliyet", 4)
    tm.record("hakan", "grid", 2)
    assert len(tm.read()) == 3
    assert tm.record("hakan", "x", 9)["ok"] is False
    s = tm.scores()
    assert s["controls"] == 2 and s["lowest"]["control"] == "grid"
    assert s["lowest"]["mean"] == 2.0


def test_audit_never_go(tmp_path, monkeypatch):
    monkeypatch.setattr(tm, "TRUST_PATH", tmp_path / "t.jsonl")
    tm.record("u", "hac", 5)
    a = tm.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["lowest"] == "hac" and a["live_allowed"] is False
