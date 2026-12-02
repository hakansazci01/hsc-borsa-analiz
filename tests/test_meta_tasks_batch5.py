"""Meta 5. parti — dürüstlük ve hız testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch5 as m


def test_g1_wf_proof():
    folds = [{"non_overlap": True}, {"non_overlap": True}]
    r = m.walk_forward_proof(folds)
    assert r["oos_before_scan"] is True and r["live_allowed"] is False
    assert m.walk_forward_proof(folds, peeked_during_scan=True)["oos_before_scan"] is False
    assert m.walk_forward_proof([{"non_overlap": False}, {"non_overlap": True}])["oos_before_scan"] is False
    assert m.walk_forward_proof([])["ok"] is False


def test_g2_pbo_gate():
    assert m.pbo_gate(0.4)["verdict"] == "NO-GO"
    assert m.pbo_gate(0.05)["verdict"] == "GO-ADAYI"
    assert m.pbo_gate(0.10)["verdict"] == "NO-GO"
    assert m.pbo_gate(None)["verdict"] == "NO-GO"


def test_g3_secret_scan():
    assert m.secret_scan(["normal log satırı", "x=1"])["leaks"] == 0
    bad = m.secret_scan(["api_key = 'abcdefghijklmnop1234'"])
    assert bad["leaks"] == 1 and "secret:logda_anahtar" in bad["reason"]
    assert m.secret_scan(None)["ok"] is False


def test_g4_latency():
    r = m.decision_latency(1000.0, 1000.5)
    assert r["latency_ms"] == 500.0 and r["breached"] is False
    assert m.decision_latency(1000.0, 1003.0)["breached"] is True
    assert m.decision_latency(1000.0, 999.0)["ok"] is False


def test_g5_screen_perf():
    assert m.screen_perf(350, 0)["passed"] is True
    assert m.screen_perf(1200, 0)["passed"] is False
    assert m.screen_perf(350, 2)["passed"] is False
    assert m.screen_perf(None, 0)["ok"] is False
