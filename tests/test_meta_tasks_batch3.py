"""Meta'nın yeni 5 görevi — ölçüm/kontrol testleri (canlı YOK, brüt YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch3 as m


def test_g1_spread_gate():
    assert m.spread_gate_ok(0.5, 1.0)["allowed"] is True
    r = m.spread_gate_ok(1.3, 1.0)
    assert r["allowed"] is False and "1.2" in r["reason"]
    assert m.spread_gate_ok(None, 1.0)["allowed"] is False
    assert m.spread_gate_ok(1.0, 1.0)["live_allowed"] is False


def test_g2_out_of_range():
    inside = m.out_of_range(100.0, 100.0, 0.015, 4)
    assert inside["outside"] is False and inside["new_layer_allowed"] is True
    outside = m.out_of_range(120.0, 100.0, 0.015, 4)
    assert outside["outside"] is True
    assert outside["new_layer_allowed"] is False and outside["close_all"] is True
    assert m.out_of_range("x", 100.0, 0.015, 4)["close_all"] is True


def test_g3_cost_split():
    r = m.cost_split(0.6, 0.25)
    assert r["advertised_fee_pct"] == 0.6
    assert r["measured_slippage_pct"] == 0.25
    assert r["total_real_cost_pct"] == 0.85
    assert r["difference_pct"] == 0.25
    assert r["live_allowed"] is False
    assert m.cost_split(None, 0.2)["ok"] is False


def test_g4_hodl_same_capital():
    r = m.hodl_compare_capital(-0.139, -18.16, 506.33)
    assert r["grid_net_try"] == -0.7
    assert r["beats_hodl"] is True  # HODL'u yendi ama net negatif
    assert r["verdict"] == "NO-GO"  # net<=0 -> yine NO-GO
    assert "net<=0" in r["reasons"]
    r2 = m.hodl_compare_capital(5.0, 1.0, 1000.0)
    assert r2["verdict"] == "GO-ADAYI" and r2["grid_net_try"] == 50.0
    assert r2["live_allowed"] is False


def test_g5_main_screen_only_three_things():
    r = m.main_screen("KAPAT", -0.5, "bakiye esik alti")
    assert set(r.keys()) == {"durum", "net_kar", "neden", "live_allowed"}
    assert r["durum"] == "KAPAT" and r["net_kar"] == "-0.5000%"
    assert r["live_allowed"] is False
    assert m.main_screen("BILINMEYEN", None, "")["durum"] == "DURAKLAT"
