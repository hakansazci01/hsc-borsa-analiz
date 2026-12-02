"""Kullanıcı eylem izi testleri — emir YOK, canlı YOK."""

from __future__ import annotations

from ui import action_trace as at


def test_record_and_read(tmp_path, monkeypatch):
    p = tmp_path / "actions.jsonl"
    monkeypatch.setattr(at, "TRACE_PATH", p)
    r = at.record_action("hakan", "paper_step", "kar_merkezi", "test")
    assert r["ok"] is True
    rows = at.read_actions("hakan")
    assert len(rows) == 1 and rows[0]["order_placed"] is False
    assert rows[0]["live_allowed"] is False
    assert at.read_actions("baska") == []
    assert at.record_action("hakan", "")["ok"] is False


def test_coverage_and_audit(tmp_path, monkeypatch):
    p = tmp_path / "actions.jsonl"
    monkeypatch.setattr(at, "TRACE_PATH", p)
    expected = ["paper_step", "cycle_probe"]
    at.record_action("hakan", "paper_step")
    c = at.coverage(expected)
    assert c["complete"] is False and c["missing"] == ["cycle_probe"]
    a = at.audit(expected)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    at.record_action("hakan", "cycle_probe")
    assert at.coverage(expected)["complete"] is True
