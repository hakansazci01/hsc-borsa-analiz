"""Kaynak kullanımı testleri — canlı YOK."""

from __future__ import annotations

from ui import resource_usage as ru


def test_measure():
    r = ru.measure(lambda: sum(range(5000)), repeats=2)
    assert r["ok"] is True and r["mean_ms"] >= 0 and r["peak_kb"] >= 0
    assert ru.measure(None)["ok"] is False


def test_battery_and_audit():
    low = ru.battery_class(10, 60)
    high = ru.battery_class(2000, 60)
    assert low["class"] == "düşük" and high["class"] == "yüksek"
    assert ru.battery_class(-1, 60)["ok"] is False
    a = ru.audit(lambda: sum(range(1000)))
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
