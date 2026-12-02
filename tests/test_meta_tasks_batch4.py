"""Meta 4. parti — sağlamlık testleri (canlı YOK, brüt YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch4 as m


def test_g1_delayed_data_no_fill():
    assert m.delayed_fill_allowed(10)["fill_allowed"] is True
    r = m.delayed_fill_allowed(20)
    assert r["fill_allowed"] is False and "15dk" in r["reason"]
    assert m.delayed_fill_allowed(None)["fill_allowed"] is False


def test_g2_idempotency():
    a = m.order_id("BTC_TRY", "BUY", 1.0, 100.0, "grid-1")
    b = m.order_id("BTC_TRY", "BUY", 1.0, 100.0, "grid-1")
    c = m.order_id("BTC_TRY", "SELL", 1.0, 101.0, "grid-1")
    assert a == b and a != c
    assert m.is_duplicate([a], a)["duplicate"] is True
    assert m.is_duplicate([a], c)["duplicate"] is False
    assert m.order_id("BTC_TRY", "BUY", "x", 100.0, "i") is None


def test_g3_gap_combined():
    r = m.gap_combined(100, 130, 0.5, 1.0, 100.0, 0.015, 4)
    assert r["spread_gate_triggered"] is False
    assert r["out_of_range_triggered"] is True
    assert r["close_all"] is True and r["new_layer_allowed"] is False
    r2 = m.gap_combined(100, 100.5, 1.5, 1.0, 100.0, 0.015, 4)
    assert r2["spread_gate_triggered"] is True
    assert r2["new_layer_allowed"] is False
    assert m.gap_combined("x", 100, 1, 1, 100, 0.015, 4)["close_all"] is True


def test_g4_pause_lock_without_user():
    r = m.stays_paused("DURAKLAT")
    assert r["state"] == "DURAKLAT" and r["auto_resume"] is False
    assert m.stays_paused("DURAKLAT", shadow_ready=True)["state"] == "DURAKLAT"
    assert m.stays_paused("DURAKLAT", manual_reset=True, shadow_ready=True)["state"] == "DEVAM"
    k = m.stays_paused("KAPAT")
    assert k["manual_reset_required"] is True and k["auto_resume"] is False


def test_g5_daily_report_only_three_things():
    r = m.daily_report(-0.139, -18.16, "net<=0 ve DSR<0.5")
    assert set(r.keys()) == {"net_kar", "hodl_karsilastirma", "duraklatma_nedeni",
                             "verdict", "live_allowed"}
    assert r["net_kar"] == "-0.1390%" and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
