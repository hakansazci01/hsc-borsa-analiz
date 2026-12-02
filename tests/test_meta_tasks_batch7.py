"""Meta 7. parti — son denetim testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch7 as m


def test_g1_zero_balance_no_crash():
    z = m.zero_balance_state(0)
    assert z["state"] == "DURAKLAT" and z["crashed"] is False
    assert m.zero_balance_state(-5)["state"] == "DURAKLAT"
    assert m.zero_balance_state(None)["state"] == "DURAKLAT"
    assert z["live_allowed"] is False


def test_g2_20pct_jump_blocks_new_layer():
    r = m.price_jump_guard(100, 125)
    assert r["new_layer_allowed"] is False and r["change_pct"] == 25.0
    assert m.price_jump_guard(100, 110)["new_layer_allowed"] is True
    assert m.price_jump_guard("x", 100)["new_layer_allowed"] is False


def test_g3_coverage_report():
    r = m.coverage_report(["a", "b", "c"], ["a", "c"])
    assert r["modules"] == 3 and r["covered"] == 2
    assert r["coverage_pct"] == 66.67 and r["missing"] == ["b"]
    assert r["live_allowed"] is False


def test_g4_user_guide_single_page():
    g = m.user_guide()
    assert g["pages"] == 1 and "DURAKLAT" in g["text"]
    assert "NO-GO" in g["text"] and "net kâr" in g["text"]
    assert g["live_allowed"] is False


def test_g5_visual_audit():
    pages = [{"name": "A", "design_ok": True}, {"name": "B", "design_ok": True}]
    assert m.visual_audit(pages, [])["passed"] is True
    r = m.visual_audit(pages + [{"name": "C", "design_ok": False}], ["bozuk"])
    assert r["passed"] is False and "C" in r["design_missing"]
    assert m.visual_audit([], [])["ok"] is False
