"""Emeklilik uygulaması testleri — silme YOK, canlı YOK."""

from __future__ import annotations

from ui import retirement_apply as ra


def test_archive_and_audit(tmp_path, monkeypatch):
    p = tmp_path / "archive.jsonl"
    monkeypatch.setattr(ra, "ARCHIVE_PATH", p)
    assert ra.archive_candidate({})["ok"] is False
    r = ra.apply_first(records=[{"control": "eski_kontrol", "reasons": ["r1"],
                                  "views": 0, "trust": 1.0}])
    assert r["ok"] is True and r["deleted"] is False
    rows = ra.read_archive()
    assert len(rows) == 1 and rows[0]["control"] == "eski_kontrol"
    a = ra.audit()
    assert a["verdict"] == "NO-GO" and a["none_deleted"] is True
    assert a["live_allowed"] is False


def test_no_candidates(tmp_path, monkeypatch):
    monkeypatch.setattr(ra, "ARCHIVE_PATH", tmp_path / "a.jsonl")
    assert ra.apply_first(records=[])["ok"] is False
