"""Erişilebilirlik testleri — canlı YOK."""

from __future__ import annotations

from ui import accessibility as ac


def test_status_has_text_and_aria():
    s = ac.status("no_go")
    assert s["ok"] is True and s["text"] == "NO-GO"
    assert s["icon"] and s["aria"] and s["label"]
    assert "NO-GO" in s["label"]
    assert ac.status("yok")["ok"] is False
    assert ac.format_status("go") == "△ GO ADAYI"


def test_scan_and_audit():
    ok = ac.scan_color_only("🟢 ÇEVRİMİÇİ")
    assert ok["accessible"] is True and ok["has_text"] is True
    bad = ac.scan_color_only("🟢")
    assert bad["accessible"] is False
    a = ac.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["inaccessible"] == 0 and a["live_allowed"] is False
