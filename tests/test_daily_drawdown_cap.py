"""GÜNLÜK DRAWDOWN CAP (P0) — modül + risk_brakes entegrasyonu.

Ağ YOK, emir YOK; cap aşıldığında dinleyicilere olay gider ve canlı izin
hiçbir durumda açılmaz.
"""
from __future__ import annotations

import json

from ui import daily_drawdown_cap as ddc


def test_cap_asilmadi():
    r = ddc.check(-100.0, 500.0, equity=10_000.0)
    assert r["ok"] is True and r["breached"] is False
    assert r["action"] == "continue"
    assert r["live_allowed"] is False and r["go"] is False


def test_cap_asilinca_dinleyicilere_fanout():
    olaylar: list[dict] = []
    dinleyici = olaylar.append
    ddc.register_listener(dinleyici)
    try:
        r = ddc.check(-600.0, 500.0, equity=10_000.0)
    finally:
        ddc.unregister_listener(dinleyici)
    assert r["breached"] is True and r["action"] == "halt_all_strategies"
    assert r["notified_listeners"] == 1
    assert olaylar and olaylar[0]["type"] == "daily_drawdown_cap"
    assert olaylar[0]["breached"] is True
    assert r["live_allowed"] is False


def test_gecersiz_veri_fail_closed():
    for args in ((None, 100.0), ("x", 100.0), (-10.0, 0)):
        r = ddc.check(*args)
        assert r["ok"] is False and r["breached"] is False
        assert r["live_allowed"] is False


def test_risk_brakes_ihlali_cap_modulunu_tetikler():
    """Gerçek emir yolu günlük zarar ihlalinde cap modülünü de çalıştırır."""
    from ui import risk_brakes as rb

    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 1000.0,
        "day_realized_pnl": -30.0, "day_unrealized_pnl": 0.0,
    }), encoding="utf-8")
    olaylar: list[dict] = []
    dinleyici = olaylar.append
    ddc.register_listener(dinleyici)
    try:
        blocked, _msg = rb.daily_loss_breached()
    finally:
        ddc.unregister_listener(dinleyici)
    assert blocked is True
    assert olaylar and olaylar[0]["breached"] is True
    assert olaylar[0]["action"] == "halt_all_strategies"
