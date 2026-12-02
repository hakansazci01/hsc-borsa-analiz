"""Değişiklik günlüğü testleri — canlı YOK."""

from __future__ import annotations

from ui import changelog as cl


def test_seed_timeline():
    t = cl.timeline()
    assert t["ok"] is True and t["versions"] >= 4
    assert t["total_controls_logged"] >= 40
    a = cl.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False


def test_record(tmp_path, monkeypatch):
    p = tmp_path / "changelog.jsonl"
    monkeypatch.setattr(cl, "CHANGELOG_PATH", p)
    r = cl.record("1.4.0", ["yeni_kontrol"], "test")
    assert r["ok"] is True
    t = cl.timeline(use_seed=False)
    assert t["versions"] == 1 and t["entries"][0]["version"] == "1.4.0"
    assert cl.record("", [])["ok"] is False
