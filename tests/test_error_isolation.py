"""Hata yalıtımı testleri — canlı YOK."""

from __future__ import annotations

from ui import error_isolation as ei


def test_safe_catches():
    ok = ei.safe("iyi", lambda: 42)
    assert ok["ok"] is True and ok["value"] == 42
    bad = ei.safe("bozuk", lambda: 1 / 0, "yedek")
    assert bad["ok"] is False and bad["value"] == "yedek"
    assert "ZeroDivisionError" in bad["error"]
    assert ei.safe("bos", None)["ok"] is False


def test_isolate_runs_all():
    r = ei.isolate([("a", lambda: 1), ("b", lambda: 1 / 0), ("c", lambda: 3)])
    assert r["total"] == 3 and r["ok_count"] == 2 and r["failed"] == 1
    assert r["results"][1]["label"] == "b"
    a = ei.audit(r["results"])
    assert a["verdict"] == "NO-GO" and a["failed"] == 1
    assert a["failed_labels"] == ["b"] and a["live_allowed"] is False
