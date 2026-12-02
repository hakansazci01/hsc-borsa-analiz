"""Model riski testleri — varsayım haritası, canlı YOK."""

from __future__ import annotations

from ui import model_risk as mr


def test_list_assumptions():
    a = mr.list_assumptions()
    assert a["ok"] is True and a["modules"] >= 10 and a["total"] >= 20
    b = mr.list_assumptions("cost_regime")
    assert b["ok"] is True and "pct→bp = 10000" in str(b["assumptions"])
    assert mr.list_assumptions("yok")["ok"] is False


def test_impact_and_audit():
    im = mr.impact(["pct→bp = 10000"])
    assert im["ok"] is True and im["count"] >= 1
    assert any(x["module"] == "cost_regime" for x in im["affected"])
    glob = mr.impact(["paper_only=True"])
    assert glob["count"] >= 1
    a = mr.audit(broken=["pct→bp = 10000"])
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["affected_modules"] >= 1 and a["live_allowed"] is False
