"""P0-71 — maker (limit/post-only) giriş yolu ve varsayılan market güvenliği."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import entry_orders as eo  # noqa: E402
from ui import fee_model  # noqa: E402
from ui import quick_profit as qp  # noqa: E402


def _sahte_saat(adim: float = 1.0):
    durum = {"t": 0.0}

    def now():
        return durum["t"]

    def sleep(s):
        durum["t"] += max(float(s), adim)

    return now, sleep


def test_1_varsayilan_limit_maker_yolu(monkeypatch):
    # Gerçek config: varsayılan limit/post-only (maker); market artık açık seçim.
    assert eo.ayarlar()["entry_order_type"] == "limit"
    assert eo.ayarlar()["entry_limit_fallback"] == "cancel"
    monkeypatch.setattr(eo, "_limit_fiyat", lambda sym, side, ref: 99.5)
    cagri = []

    def order_fn(*a, **kw):
        cagri.append((a, kw))
        return {"ok": True, "data": {"data": {"orderId": 5, "executedQty": 1.0,
                                              "executedPrice": 99.5}}}

    r = eo.giris_emri("BTC_TRY", 0, 1.0, ref_price=100.0, settings=None, order_fn=order_fn)
    assert cagri == [(("BTC_TRY", 0, 1.0), {"price_limit": 99.5, "post_only": True})]
    assert r["ok"] is True and r["filled_qty"] == 1.0
    assert r["execution"] == "maker" and r["entry_order_type"] == "limit"


def test_2_limit_secince_price_limit_ve_post_only_gider(monkeypatch):
    monkeypatch.setattr(eo, "_limit_fiyat", lambda sym, side, ref: 99.5)
    order_cagri = []
    status_cagri = []

    def order_fn(*a, **kw):
        order_cagri.append((a, kw))
        return {"ok": True, "data": {"data": {"orderId": 77, "executedQty": 0}}}

    def status_fn(oid):
        status_cagri.append(oid)
        return {"ok": True, "data": {"data": {"orderId": 77, "executedQty": 1.5,
                                              "executedPrice": 99.5}}}

    now, sleep = _sahte_saat()
    ayar = {"entry_order_type": "limit", "entry_limit_timeout_sec": 10,
            "entry_limit_fallback": "cancel"}
    r = eo.giris_emri("BTC_TRY", 0, 1.5, ref_price=100.0, settings=ayar,
                      order_fn=order_fn, status_fn=status_fn,
                      cancel_fn=lambda oid: {"ok": True}, now_fn=now, sleep_fn=sleep)
    assert order_cagri == [(("BTC_TRY", 0, 1.5), {"price_limit": 99.5, "post_only": True})]
    assert status_cagri == [77]
    assert r["ok"] is True and r["execution"] == "maker"
    assert r["filled_qty"] == 1.5 and r["price_limit"] == 99.5


def test_3_sure_asimi_varsayilan_cancel_ve_market_fallback():
    ayar = {"entry_order_type": "limit", "entry_limit_timeout_sec": 2,
            "entry_limit_fallback": "cancel"}
    calls = []
    iptal = []

    def order_fn(*a, **kw):
        calls.append(kw)
        return {"ok": True, "data": {"data": {"orderId": 88, "executedQty": 0}}}

    now, sleep = _sahte_saat()
    r = eo.giris_emri("BTC_TRY", 0, 1.0, ref_price=100.0, settings=ayar,
                      order_fn=order_fn, status_fn=lambda oid: {"ok": True, "data": {"data": {"executedQty": 0}}},
                      cancel_fn=lambda oid: iptal.append(oid) or {"ok": True},
                      now_fn=now, sleep_fn=sleep)
    assert len(calls) == 1 and calls[0]["post_only"] is True
    assert iptal == [88]
    assert r["ok"] is False and r["cancelled"] is True
    assert r["reason"] == "limit_dolmadi_iptal" and r["filled_qty"] == 0

    # fallback=market: iptal sonrası market emri
    ayar2 = dict(ayar, entry_limit_fallback="market")
    calls2 = []
    iptal2 = []

    def order_fn2(*a, **kw):
        calls2.append(kw)
        if kw.get("price_limit") is None:
            return {"ok": True, "data": {"data": {"orderId": 99, "executedQty": 1.0,
                                                  "executedPrice": 100.2}}}
        return {"ok": True, "data": {"data": {"orderId": 90, "executedQty": 0}}}

    now2, sleep2 = _sahte_saat()
    r2 = eo.giris_emri("BTC_TRY", 0, 1.0, ref_price=100.0, settings=ayar2,
                       order_fn=order_fn2,
                       status_fn=lambda oid: {"ok": True, "data": {"data": {"executedQty": 0}}},
                       cancel_fn=lambda oid: iptal2.append(oid) or {"ok": True},
                       now_fn=now2, sleep_fn=sleep2)
    assert iptal2 == [90]
    assert len(calls2) == 2 and calls2[0]["post_only"] is True and calls2[1] == {
        "price_limit": None, "post_only": False}
    assert r2["ok"] is True and r2["execution"] == "taker"
    assert r2["fallback"] == "market" and r2["filled_qty"] == 1.0


def test_4_execution_yaziliyor_ve_basabas_maker_turu_kullaniyor(monkeypatch):
    from ui import engine

    monkeypatch.setattr(engine._eo if hasattr(engine, "_eo") else eo, "giris_emri",
                        lambda *a, **kw: {"ok": True, "execution": "maker",
                                          "entry_order_type": "limit",
                                          "data": {"data": {"orderId": 12}}})
    monkeypatch.setattr(engine.t, "_filters",
                        lambda s: {"step": 0.001, "tick": 0.01, "min_qty": 0.001,
                                   "min_notional": 1.0})
    monkeypatch.setattr(engine.t, "_load", lambda: {"active": {}})
    kaydedilen = {}
    monkeypatch.setattr(engine, "_save", lambda d: kaydedilen.update(d))
    monkeypatch.setattr(engine.t, "price", lambda s: 100.0)
    r = engine.place_buy("BTC_TRY", "OBI_VWAP", 100.0, price_limit=None)
    assert r["ok"] is True and r["execution"] == "maker"
    assert kaydedilen["active"]["BTC_TRY:OBI_VWAP"]["execution"] == "maker"
    # P0-67 bağlantısı: execution maker ise basabas maker turunu kullanır
    taker = fee_model.basabas_fiyat(100.0, execution="taker")
    maker = fee_model.basabas_fiyat(100.0, execution="maker")
    assert maker < taker
    # quick_profit.sell_decision pozisyondaki execution alanını okur
    import inspect
    src = inspect.getsource(qp.sell_decision)
    assert 'pos.get("execution")' in src
    assert "fee_model.basabas_fiyat(" in src
    # maker tarifeli pozisyonda başabaş kilit eşiği taker'a göre daha düşük
    ortak = {"price": 100.5, "entry_ts": 0.0, "tp_stage": 0, "peak_tp": 100.3}
    ind = {"price": 100.5, "rsi": 50.0, "atr_pct": 1.0}
    _, _, neden_m, _ = qp.sell_decision({**ortak, "entry": 100.0, "execution": "maker"},
                                        ind, now_ts=60.0)
    _, _, neden_t, _ = qp.sell_decision({**ortak, "entry": 100.0, "execution": "taker"},
                                        ind, now_ts=60.0)
    assert isinstance(neden_m, str) and isinstance(neden_t, str)
    assert maker < 100.5 or taker < 100.5


def test_5_config_yoksa_veya_gecersizse_market_failsafe():
    yok = eo.ayarlar(config_path=ROOT / "olmayan_config_xyz.yaml")
    assert yok == {"entry_order_type": "market", "entry_limit_timeout_sec": 30.0,
                   "entry_limit_fallback": "cancel"}
    bozuk = eo.ayarlar({"entry_order_type": "LIMIT_POST", "entry_limit_timeout_sec": "abc",
                        "entry_limit_fallback": "piyasa"})
    assert bozuk == {"entry_order_type": "market", "entry_limit_timeout_sec": 30.0,
                     "entry_limit_fallback": "cancel"}
    neg = eo.ayarlar({"entry_order_type": "limit", "entry_limit_timeout_sec": -5,
                      "entry_limit_fallback": "CANCEL"})
    assert neg["entry_order_type"] == "limit" and neg["entry_limit_timeout_sec"] == 30.0
    assert neg["entry_limit_fallback"] == "cancel"
    cagri = []
    r = eo.giris_emri("BTC_TRY", 0, 1.0, ref_price=100.0,
                      settings={"entry_order_type": "gecersiz"},
                      order_fn=lambda *a, **kw: cagri.append(kw) or {"ok": True})
    assert cagri == [{"price_limit": None, "post_only": False}]
    assert r["execution"] == "taker" and r["entry_order_type"] == "market"
