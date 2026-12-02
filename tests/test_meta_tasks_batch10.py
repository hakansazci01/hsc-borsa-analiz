"""Meta 10. parti — göreceli performans/stres/özet testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch10 as m


def test_g1_relative_bear():
    r = m.relative_performance(-0.071, -18.162, bear=True)
    assert r["market"] == "düşüş" and r["grid_better"] is True
    assert r["absolute_profit"] is False and r["verdict"] == "NO-GO"
    assert m.relative_performance(None, -1)["ok"] is False


def test_g2_capital_preservation():
    r = m.capital_preservation([100, 105, 88, 95])
    assert r["max_dd_pct"] == -16.190476 and r["preserved"] is False
    assert m.capital_preservation([100, 101, 102])["preserved"] is True
    assert m.capital_preservation([100])["ok"] is False
    assert m.capital_preservation([100, "x"])["ok"] is False


def test_g3_stress_50pct():
    r = m.stress_btc_drop(50, 506, 2)
    assert r["state"] == "KAPAT" and r["close_all"] is True
    assert r["new_layers_allowed"] is False and r["live_allowed"] is False
    s = m.stress_btc_drop(10, 506, 1)
    assert s["state"] == "DURAKLAT" and s["close_all"] is False
    assert m.stress_btc_drop("x", 506, 1)["ok"] is False


def test_g4_guide_updated():
    assert m.guide_updated(True, True, 1)["updated"] is True
    assert m.guide_updated(True, False, 1)["updated"] is False
    assert m.guide_updated(True, True, 2)["updated"] is False


def test_g5_system_summary_three_fields():
    r = m.system_summary("DURAKLAT", -0.139, "Hiçbir şey")
    assert set(r.keys()) == {"durum", "net", "ne_yapilacak", "fields", "live_allowed"}
    assert r["durum"] == "DURAKLAT" and r["net"] == "-0.1390%"
    assert r["fields"] == 3 and r["live_allowed"] is False
