"""Gözlemlenen sinyal kapısı testleri — canlı YOK."""

from __future__ import annotations

from ui import observed_signal_gate as g


def test_observed_signal():
    s = g.observed_signal("HMM", 2)
    assert s["mode"] == "OBSERVED_ONLY" and s["affects_decision"] is False
    assert s["live_allowed"] is False


def test_decision_gate_fail_closed():
    fail = g.decision_gate({"wf_verified": True, "dsr_pass": True})
    assert fail["go"] is False and "pbo_pass" in fail["failed"]
    full = {k: True for k in g.REQUIRED_GATES}
    assert g.decision_gate(full)["go"] is True
    assert g.decision_gate(None)["ok"] is False


def test_apply_or_observe():
    full = {k: True for k in g.REQUIRED_GATES}
    go = g.decision_gate(full)
    sig = g.observed_signal("BOCPD", 0.9)
    r = g.apply_or_observe(sig, go, "DURAKLAT")
    assert r["changed"] is False and r["live_allowed"] is False
    no = g.apply_or_observe(sig, g.decision_gate({}), "DEVAM")
    assert no["mode"] == "OBSERVED_ONLY" and no["decision"] == "DEVAM"
