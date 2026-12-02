"""Meta 12. parti — düzeltilmiş maliyet testleri (resmi fee, canlı YOK)."""

from __future__ import annotations

from ui import fee_corrected as f


def test_g1_official_maker():
    assert f.OFFICIAL_MAKER_PCT == 0.10
    assert f.corrected_cost(False)["maker_pct"] == 0.10
    assert f.fee_assumption_guard(0.09)["alert"] is True
    assert f.fee_assumption_guard(0.10)["alert"] is False


def test_g2_corrected_net():
    r = f.corrected_net([1.5, 1.4, 1.6])
    assert r["trades"] == 3 and r["gross_avg_pct"] == 1.5
    assert r["net_after_cost_pct"] == 1.0
    assert r["verdict"] == "GO-ADAYI"
    assert f.corrected_net([0.5, 0.4])["verdict"] == "NO-GO"


def test_g3_scenarios_side_by_side():
    r = f.scenario_compare()
    assert r["normal"]["maker_pct"] == 0.10
    assert r["bnb"]["maker_pct"] == 0.075
    assert r["saving_pct"] == 0.05
    assert r["live_allowed"] is False


def test_g4_assumption_guard():
    g = f.fee_assumption_guard(0.09)
    assert g["alert"] is True and "0.09" in g["reason"]
    assert f.fee_assumption_guard(None)["ok"] is False


def test_g5_v12_item1_applied_with_test():
    # v1.2 madde 1: doğrulanmış maliyet + test ile uygulandı.
    assert f.corrected_cost(False)["round_trip_pct"] == 0.5
    assert f.corrected_cost(True)["round_trip_pct"] == 0.45
