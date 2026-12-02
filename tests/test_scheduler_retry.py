# -*- coding: utf-8 -*-
"""::DEV87 — zamanlayıcı işi YAPMADAN 'tamamlandı' demesin."""
from __future__ import annotations

from pathlib import Path

from ui import autonomous_scheduler as sched

ROOT = Path(__file__).resolve().parent.parent


def test_due_does_not_mark_before_success(tmp_path, monkeypatch):
    monkeypatch.setattr(sched, "_STATE_FILE", tmp_path / "scheduler_last.json")
    monkeypatch.setattr(sched, "LAST", {})
    p = sched._due_hourly("gorev")
    assert p  # periyot döner
    assert sched._state().get("gorev") is None  # HENÜZ işaretlenmedi
    assert sched._due_hourly("gorev") == p  # aynı periyotta tekrar uygun

    sched._done("gorev", p)
    assert sched._state().get("gorev") == str(p)
    assert sched._due_hourly("gorev") is False  # artık tamamlandı


def test_failed_work_is_retried_next_tick():
    src = (ROOT / "ui" / "autonomous_scheduler.py").read_text(encoding="utf-8")
    assert "_done(\"summary\", p)" in src
    assert "tekrar denenecek" in src
    # Eski desen: _due içinde _mark + return True (başarısız iş kaçıyordu).
    assert "    _mark(key, period)\n    return True" not in src


def test_weekly_audit_due_marks_only_after_status():
    src = (ROOT / "ui" / "autonomous_scheduler.py").read_text(encoding="utf-8")
    assert "_done(\"weekly_audit\", period)" in src
    assert "signed = weekly_audit.status() is True" in src
