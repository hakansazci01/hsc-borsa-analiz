"""Meta AI <-> OpenCode işbirliği protokolü — durum makinesi testleri.

HARD RULES: emir YOK, ağ YOK, live ASLA açılmaz.
"""

from __future__ import annotations

import pytest

from ui import meta_loop as ml


def _hyp(state, hid="H1", family="grid_geometry", parameter="gap_pct",
         expected=0.9, falsifier="30 döngüde net <= 0"):
    return ml.record_hypothesis(
        state, hid=hid, family=family, parameter=parameter,
        expected_net_pct=expected, falsifier=falsifier,
    )


def _good_result(**overrides):
    base = {
        "hid": "H1", "decision": "KABUL", "net_profit_try": 12.5, "cycles": 40,
        "fee_pct": 0.6, "slippage_pct": 0.1, "logs_complete": True, "gross_claim": False,
        "order_size_try": 25.0, "min_order_try": 5.0, "bottleneck": "",
    }
    base.update(overrides)
    return base


def test_protocol_shape_and_live_never_allowed():
    p = ml.protocol()
    assert len(p["steps"]) == 5
    assert [s["n"] for s in p["steps"]] == [1, 2, 3, 4, 5]
    assert p["gates"]["min_cycles"] == 30
    assert p["gates"]["gross_claim_forbidden"] is True
    assert p["gates"]["max_rejects_per_family"] == 3
    assert p["gates"]["max_total_rejects"] == 5
    assert p["live_allowed"] is False
    s = ml.new_state()
    assert s["live_allowed"] is False
    assert s["stopped"] is False


def test_hypothesis_validation_fail_closed():
    s = ml.new_state()
    assert _hyp(s)["ok"] is True
    assert _hyp(s, hid="H1")["reasons"] == ["hypothesis:duplicate_id"]
    assert _hyp(s, hid="H2", family="unknown_family")["reasons"] == ["hypothesis:unknown_family"]
    assert _hyp(s, hid="H2", parameter="")["reasons"] == ["hypothesis:parameter_missing"]
    assert _hyp(s, hid="H2", falsifier="")["reasons"] == ["hypothesis:falsifier_missing"]
    assert _hyp(s, hid="H2", expected=float("nan"))["reasons"] == ["hypothesis:expected_net_invalid"]
    assert len(s["rounds"]) == 1


def test_accept_good_result():
    s = ml.new_state()
    _hyp(s)
    r = ml.record_result(s, **_good_result())
    assert r["ok"] is True
    assert r["decision"] == "KABUL"
    assert r["next_action"] == "NEW_HYPOTHESIS"
    assert r["live_allowed"] is False
    assert s["total_rejects"] == 0
    assert s["rounds"][0]["result"]["decision"] == "KABUL"


@pytest.mark.parametrize("field,bad,token", [
    ("cycles", 29, "accept:cycles_below_30"),
    ("net_profit_try", 0, "accept:net_not_positive_after_costs"),
    ("net_profit_try", -1, "accept:net_not_positive_after_costs"),
    ("fee_pct", 0, "accept:fee_not_applied"),
    ("slippage_pct", -1, "accept:slippage_not_applied"),
    ("logs_complete", False, "accept:logs_incomplete"),
    ("gross_claim", True, "accept:gross_claim_forbidden"),
    ("order_size_try", 4.0, "accept:below_min_order"),
])
def test_accept_downgraded_on_bad_evidence(field, bad, token):
    s = ml.new_state()
    _hyp(s)
    r = ml.record_result(s, **_good_result(**{field: bad}))
    assert r["decision"] == "RED"
    assert token in r["reasons"]
    assert r["next_action"] == "NEW_HYPOTHESIS"  # 1. red -> aynı ailede yeni hipotez


def test_three_rejects_same_family_switches_family():
    s = ml.new_state()
    for i in range(1, 4):
        _hyp(s, hid=f"H{i}")
        r = ml.record_result(s, **_good_result(hid=f"H{i}", decision="RED"))
        assert r["family_rejects"] == i
        assert r["next_action"] == ("CHANGE_FAMILY" if i == 3 else "NEW_HYPOTHESIS")
        if i < 3:
            assert s["stopped"] is False
    assert s["total_rejects"] == 3


def test_five_total_rejects_stops_and_never_goes_live():
    s = ml.new_state()
    families = ["grid_geometry", "cost_model", "signal_quality", "risk_sizing", "data_handling"]
    for i, fam in enumerate(families, 1):
        _hyp(s, hid=f"H{i}", family=fam)
        r = ml.record_result(s, **_good_result(hid=f"H{i}", decision="RED"))
        if i < 5:
            assert r["next_action"] == "NEW_HYPOTHESIS"
            assert s["stopped"] is False
    assert s["total_rejects"] == 5
    assert s["stopped"] is True
    assert r["next_action"] == "STOP"
    assert s["live_allowed"] is False
    # Durdurulmuş döngü yeni hipotez/sonuç kabul etmez.
    assert _hyp(s, hid="H6")["ok"] is False


def test_unknown_id_and_double_result_rejected():
    s = ml.new_state()
    assert ml.record_result(s, **_good_result(hid="NOPE"))["reasons"] == ["result:unknown_id"]
    _hyp(s)
    assert ml.record_result(s, **_good_result())["ok"] is True
    assert ml.record_result(s, **_good_result())["reasons"] == ["result:already_recorded"]


def test_summary_shape_and_no_live():
    s = ml.new_state()
    _hyp(s)
    ml.record_result(s, **_good_result(decision="RED"))
    out = ml.summary(s)
    assert out["rounds"][0]["id"] == "H1"
    assert out["rounds"][0]["decision"] == "RED"
    assert out["rounds"][0]["cycles"] == 40
    assert out["total_rejects"] == 1
    assert out["live_allowed"] is False
