"""Ücret duyarlılığı testleri — sıfır ücret sınırı, canlı YOK."""

from __future__ import annotations

from ui import fee_sensitivity as fs


def test_round_trip_and_net():
    assert fs.round_trip_bps(0.0010) == 50.0  # 2×10 + 10 spread + 2×10 kayma
    r = fs.net_at_fee(70, 0.0010)
    assert r["ok"] is True and r["cost_bps"] == 50.0
    assert r["net_bps"] == 70 - 50 - 0.8
    assert fs.net_at_fee(None, 0.001)["ok"] is False


def test_breakeven():
    be = fs.breakeven_commission(30.8)
    assert be["ok"] is True and abs(be["breakeven_commission_pct"]) < 1e-9
    neg = fs.breakeven_commission(30)
    assert neg["zero_fee_loses"] is True and neg["breakeven_bps"] < 0
    assert fs.breakeven_commission(None)["ok"] is False


def test_tier_sweep():
    r = fs.tier_sweep(30.8)
    assert r["ok"] is True and len(r["rows"]) == len(fs.FEE_TIERS)
    assert all(x["net_bps"] <= 0 for x in r["rows"])
    r2 = fs.tier_sweep(200)
    assert r2["first_profitable_tier"] is not None


def test_audit_zero_fee_robust():
    # gerçek grid: toplam -274.96, komisyon 5.98 → brüt -268.98
    a = fs.audit(-268.98, 2, 506.0)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["zero_fee_loses"] is True
    assert all(x["profitable"] is False for x in a["rows"])
    assert a["live_allowed"] is False
    assert fs.audit(None, 2, 506.0)["ok"] is False
