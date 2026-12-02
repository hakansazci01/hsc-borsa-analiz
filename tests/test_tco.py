"""TCO testleri — canlı YOK."""

from __future__ import annotations

from ui import tco


def test_estimate():
    e = tco.estimate(69)
    assert e["ok"] is True and e["controls"] == 69
    assert e["total_tl"] == e["build_tl"] + e["maintenance_tl"] + e["risk_tl"]
    assert tco.estimate(-1)["ok"] is False


def test_audit_never_go():
    a = tco.audit(69)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["total_tl"] > 0 and a["live_allowed"] is False
