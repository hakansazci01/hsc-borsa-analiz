"""P0-72 — kısmi dolumda pozisyon miktarı gerçekten dolan miktar olmalı."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import engine, entry_orders as eo  # noqa: E402


def test_market_yaniti_dolum_miktarini_tasir():
    """Borsa yanıtı executedQty taşıyorsa entry_orders filled_qty döndürür."""
    r = eo.giris_emri(
        "BTC_TRY", 0, 1.0, ref_price=100.0,
        settings={"entry_order_type": "market"},
        order_fn=lambda *a, **kw: {
            "ok": True,
            "data": {"data": {"orderId": 7, "executedQty": "0.4"}}})
    assert r["ok"] is True and r["execution"] == "taker"
    assert r["filled_qty"] == 0.4


def test_dolan_miktar_tam_kismi_sifir_ve_bilinmeyen():
    assert eo.dolan_miktar({"filled_qty": 1.0}, 1.0) == 1.0          # tam
    assert eo.dolan_miktar(
        {"data": {"data": {"executedQty": "0.4"}}}, 1.0) == 0.4        # kısmi
    assert eo.dolan_miktar({"filled_qty": 0}, 1.0) == 0.0            # sıfır
    assert eo.dolan_miktar({"ok": True}, 1.0) == 1.0                 # alan yok → eski
    assert eo.dolan_miktar({"filled_qty": "abc"}, 1.0) == 0.0        # bozuk → 0


def _hazirla(monkeypatch, filled):
    kaydedilen: dict = {}
    loglar: list[str] = []
    monkeypatch.setattr(eo, "giris_emri", lambda *a, **kw: {
        "ok": True, "filled_qty": filled, "execution": "taker",
        "entry_order_type": "market", "data": {"data": {"orderId": 12}}})
    monkeypatch.setattr(engine.t, "_filters", lambda s: {
        "step": 0.001, "tick": 0.01, "min_qty": 0.001, "min_notional": 1.0})
    monkeypatch.setattr(engine.t, "price", lambda s: 100.0)
    monkeypatch.setattr(engine.t, "_load", lambda: {"active": {}})
    monkeypatch.setattr(engine, "_save", lambda d: kaydedilen.update(d))
    monkeypatch.setattr(engine, "_log", lambda m: loglar.append(str(m)))
    return kaydedilen, loglar


def test_place_buy_kismi_dolumda_dolan_miktari_yazar(monkeypatch):
    kaydedilen, _ = _hazirla(monkeypatch, 0.4)
    r = engine.place_buy("BTC_TRY", "OBI_VWAP", 100.0)
    assert r["ok"] is True and r["qty"] == 0.4
    kayit = kaydedilen["active"]["BTC_TRY:OBI_VWAP"]
    assert kayit["qty"] == 0.4 and kayit["filled_qty"] == 0.4
    assert kayit["requested_qty"] == 1.0


def test_place_buy_tam_dolum_degismedi(monkeypatch):
    kaydedilen, _ = _hazirla(monkeypatch, 1.0)
    r = engine.place_buy("BTC_TRY", "OBI_VWAP", 100.0)
    assert r["ok"] is True and r["qty"] == 1.0
    assert kaydedilen["active"]["BTC_TRY:OBI_VWAP"]["qty"] == 1.0


def test_place_buy_sifir_dolumda_pozisyon_yok(monkeypatch):
    kaydedilen, loglar = _hazirla(monkeypatch, 0.0)
    r = engine.place_buy("BTC_TRY", "OBI_VWAP", 100.0)
    assert r["ok"] is False and r["filled_qty"] == 0.0
    assert "active" not in kaydedilen
    assert any("dolmadı" in x for x in loglar)
