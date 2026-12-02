"""NO-GO izleme/uyarı testleri — emir YOK, canlı YOK."""

from __future__ import annotations

from ui import go_watchdog as gw


def test_snapshot_fail_closed():
    s = gw.snapshot()
    assert s["edge_go"] is False and s["paper_only"] is True
    assert s["live"] is False and s["armed"] is False
    assert s["verdict"] == "NO-GO" and s["live_allowed"] is False


def test_compare_detects_critical():
    a = gw.snapshot()
    b = gw.snapshot(live=True)
    d = gw.compare(a, b)
    assert d["ok"] is True and d["changed"] is True and d["critical"] is True
    assert d["changes"][0]["field"] == "live"
    same = gw.compare(a, gw.snapshot())
    assert same["changed"] is False
    assert gw.compare(None, a)["ok"] is False


def test_record_and_report(tmp_path, monkeypatch):
    p = tmp_path / "alerts.jsonl"
    monkeypatch.setattr(gw, "ALERT_PATH", p)
    d = gw.compare(gw.snapshot(), gw.snapshot(edge_go=True))
    r = gw.record(d["changes"])
    assert r["written"] >= 1
    alerts = gw.read_alerts()
    assert any(x["field"] == "edge_go" and x["severity"] == "KRITIK" for x in alerts)
    rep = gw.daily_report(alerts=alerts)
    assert "NO-GO İZLEME" in rep["text"] and rep["critical_count"] >= 1


def test_audit_never_go():
    a = gw.audit(previous=gw.snapshot(), current=gw.snapshot(live=True))
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["critical"] is True and a["live_allowed"] is False
