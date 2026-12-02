"""Veri gecikme izleme testleri — canlı YOK."""

from __future__ import annotations

import time

from ui import feed_latency as fl


def test_measure_status():
    now = time.time()
    fresh = fl.measure(now - 5 * 60, now=now)
    late = fl.measure(now - 20 * 60, now=now)
    crit = fl.measure(now - 40 * 60, now=now)
    assert fresh["status"] == "TAZE" and fresh["warning"] is False
    assert late["status"] == "GECIKMELİ" and late["warning"] is False
    assert crit["status"] == "KRİTİK-GECİKME" and crit["warning"] is True
    assert fl.measure("x")["ok"] is False


def test_monitor_audit():
    rows = [{"ok": True, "age_min": 5}, {"ok": True, "age_min": 40}]
    m = fl.monitor(rows)
    assert m["samples"] == 2 and m["breaches"] == 1
    assert fl.monitor([])["ok"] is False
    a = fl.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
