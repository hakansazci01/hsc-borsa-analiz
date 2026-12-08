"""Test alarm drill testleri — ağ YOK, gizli değer YOK, canlı YOK."""

from __future__ import annotations

from ui import notify


def test_alarm_drill_no_network(tmp_path, monkeypatch):
    p = tmp_path / "drill.jsonl"
    monkeypatch.setattr(notify, "DRILL_PATH", p)
    r = notify.alarm_drill(settings={})
    assert r["ok"] is True and r["go"] is False
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert r["channels"] == 3 and r["privacy_ok"] is True
    assert p.exists() and p.read_text(encoding="utf-8").strip()


def test_lockfile_pinned():
    """Ortam tekrar üretilebilir: tüm sürümler sabitlenmiş (::ONAY24)."""
    from pathlib import Path
    lock = Path(__file__).resolve().parent.parent / "requirements.lock.txt"
    assert lock.exists()
    lines = [x.strip() for x in lock.read_text(encoding="utf-8").splitlines()
             if x.strip() and not x.strip().startswith("#")]
    assert len(lines) > 50
    assert all("==" in x and ">=" not in x for x in lines)
