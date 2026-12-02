"""Meta 13. parti — temizlik/kayma/kılavuz/denetim testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch13 as m


def test_g1_leftover_scan():
    assert m.leftover_scan(["x=1", "maker=0.10"])["clean"] is True
    r = m.leftover_scan(["maker=0.09 eski"])
    assert r["clean"] is False and r["leftovers"] == 1
    assert m.leftover_scan(None)["ok"] is False


def test_g2_slippage_validation():
    r = m.slippage_validation(0.1, 0.12)
    assert r["verified"] is True and r["difference_pct"] == 0.02
    assert m.slippage_validation(0.1, 0.15)["verified"] is False
    assert m.slippage_validation(None, 0.1)["ok"] is False


def test_g3_updated_guide():
    g = m.updated_guide()
    assert g["pages"] == 1 and "NO-GO" in g["text"]
    assert "-0.216" in g["text"] and g["has_corrected_cost"] is True


def test_g4_bnb_scenario_applied():
    from ui import fee_corrected as fc
    assert fc.corrected_cost(True)["maker_pct"] == 0.075
    assert fc.corrected_cost(False)["maker_pct"] == 0.10
    assert m.NET_BNB > m.NET_CORRECTED  # BNB daha az zarar ama hâlâ negatif


def test_g5_full_audit():
    r = m.full_audit(496, "SONUÇ: 14/14 PASS", True)
    assert r["verdict"] == "NO-GO" and r["passed"] is True
    assert m.full_audit(10, "13/14", True)["passed"] is False
    assert r["live_allowed"] is False
