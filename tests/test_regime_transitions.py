"""Rejim geçiş matrisi testleri — mekanizma, canlı YOK."""

from __future__ import annotations

from ui import regime_transitions as rt


def test_transition_matrix():
    seq = ["yatay"] * 30 + ["trend"] * 20 + ["yatay"] * 30
    m = rt.transition_matrix(seq)
    assert m["ok"] is True and len(m["matrix"]) == 3
    for row in m["matrix"]:
        assert abs(sum(row) - 1.0) < 1e-6 or sum(row) == 0.0
    assert rt.transition_matrix(["yatay"] * 5)["ok"] is False


def test_expected_duration():
    seq = ["yatay"] * 40 + ["trend"] * 10 + ["karisik"] * 20
    d = rt.expected_duration(seq)
    assert d["ok"] is True
    assert d["by_regime"]["yatay"]["mean_bars"] == 40
    assert abs(d["by_regime"]["trend"]["share"] - 20 / 140) < 1e-6
    assert rt.expected_duration([])["ok"] is False


def test_expected_lifetime_and_audit():
    seq = ["yatay"] * 40 + ["trend"] * 20 + ["karisik"] * 40
    a = rt.audit(seq)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["expected_lifetime_bars"] is not None
    assert a["live_allowed"] is False
    # karisik'ten hic gecis yoksa satir sifir kalir -> uniform fallback
    only = ["yatay"] * 30 + ["trend"] * 30
    assert rt.audit(only)["expected_lifetime_bars"] is not None
