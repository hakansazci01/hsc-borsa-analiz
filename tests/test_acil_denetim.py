# -*- coding: utf-8 -*-
"""::DEV244 — acil satış, 72s rapor ve K/Z panosu (emir taklit, ağ yok)."""
from __future__ import annotations

from ui import acil_denetim as ad


def _hesap(path, params=None, signed=False):
    return True, {"data": {"accountAssets": [
        {"asset": "TRY", "free": "20", "locked": "0"},
        {"asset": "BNB", "free": "0.01", "locked": "0"},
        {"asset": "ZERO", "free": "0", "locked": "0"},
    ]}}


def test_emergency_requires_explicit_confirm(monkeypatch):
    assert ad.emergency_flat("u", confirm=False, phrase=ad.PHRASE)["ok"] is False
    assert ad.emergency_flat("u", confirm=True, phrase="YANLIŞ")["ok"] is False


def test_emergency_sells_and_locks(monkeypatch, tmp_path):
    monkeypatch.setattr(ad, "LEDGER", tmp_path / "acil.jsonl")
    monkeypatch.setattr(ad.bt, "_request", _hesap)
    monkeypatch.setattr(ad, "_fiyat", lambda asset: 1000.0 if asset == "BNB" else 0.0)
    orders = []
    monkeypatch.setattr(ad.tr_scalper, "_order",
                        lambda sym, side, qty: orders.append((sym, side, qty))
                        or {"ok": True, "reason": "test"})
    engaged = []
    monkeypatch.setattr(ad.kill_switch, "engage",
                        lambda reason, actor: engaged.append(reason) or {"ok": True})
    monkeypatch.setattr(ad.kill_switch, "is_active", lambda: True)
    monkeypatch.setattr(ad.ke, "disarm_auto", lambda user: {"ok": True})
    r = ad.emergency_flat("u", confirm=True, phrase=ad.PHRASE)
    assert r["ok"] is True and r["order_sent"] is True
    assert orders == [("BNB_TRY", 1, 0.01)]  # Binance TR: 1=SAT
    assert engaged == ["emergency_flat"] and r["kill_switch"] is True
    assert ad.LEDGER.exists()


def test_dashboard_and_72h_report():
    k = ad.kar_zarar("u")
    assert k["ok"] is True and "kagit_net_pct" in k and k["verdict"] == "NO-GO"
    r = ad.rapor_72s("u")
    assert r["ok"] is True and r["go"] is False and "oneri" in r


def test_page_registered():
    nav = (ad.ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/acil_denetim.py" in nav
