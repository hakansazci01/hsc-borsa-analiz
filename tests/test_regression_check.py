"""Sürüm karşılaştırma testleri — canlı YOK."""

from __future__ import annotations

from ui import regression_check as rc


def test_compare_detects_regression():
    old = {"tests_passed": 850, "errors": 1, "controls": 60}
    new = {"tests_passed": 840, "errors": 3, "controls": 62}
    c = rc.compare(old, new)
    assert c["ok"] is True and c["regressed"] is True
    kinds = {x["metric"]: x["kind"] for x in c["changes"]}
    assert kinds["tests_passed"] == "gerileme"
    assert kinds["errors"] == "gerileme"
    assert kinds["controls"] == "iyileşme"
    assert rc.compare(old, old)["regressed"] is False
    assert rc.compare(None, new)["ok"] is False


def test_audit_never_go():
    a = rc.audit({"errors": 1}, {"errors": 2})
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["regressed"] is True and a["live_allowed"] is False
