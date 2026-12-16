"""P0-49 — Bybit emri idempotent defterden geçer + bilinmiyor mutabakatı sürücüde.

Ağ YOK, gerçek emir YOK: Bybit `_request` sahte; defter tmp_path'te.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from borsa_bot.exchange_base import Order, OrderSide, OrderType, TimeInForce
from ui import emir_defteri as ed


class SahteBybitIstek:
    """BybitExchange._request taklidi: çağrıları kaydeder, istenirse patlar."""

    def __init__(self):
        self.cagrilar: list[dict] = []
        self.cevap: object = None

    def __call__(self, path, params=None, *, signed=False, method="GET", **kw):
        self.cagrilar.append({"path": path, "params": dict(params or {}),
                              "method": method, "signed": signed})
        if isinstance(self.cevap, BaseException):
            raise self.cevap
        if self.cevap is not None:
            return self.cevap
        return True, {"retCode": 0, "retMsg": "OK", "result": {"orderId": "b-1"}}


@pytest.fixture()
def bybit_ortam(tmp_path, monkeypatch):
    from borsa_bot.config import Config
    from borsa_bot.exchanges.bybit import BybitExchange
    from ui import order_gateway as og
    from ui import order_integrity as oi

    defter = tmp_path / "pending_orders.jsonl"
    monkeypatch.setattr(ed, "PENDING_ORDERS", defter)
    monkeypatch.setattr(ed, "zaman_bucket", lambda *a, **k: "p049")
    monkeypatch.setattr(og, "guard_order", lambda *a, **k: (True, "gateway_ok", {}))
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(og, "_mark_arrival", lambda: None)
    monkeypatch.setattr(oi, "record", lambda *a, **k: None)
    monkeypatch.setattr(oi, "intent_id", lambda *a, **k: "intent-p049")

    ex = BybitExchange(Config(), api_key="testkey", api_secret="testsecret")
    ex._get_credentials = lambda: ("testkey", "testsecret")
    ex._configured = lambda: True
    ex._clock_blocked = False
    fx = SahteBybitIstek()
    ex._request = fx
    return ex, fx, defter


def _order() -> Order:
    return Order(symbol="BTCUSDT", side=OrderSide.BUY, type=OrderType.LIMIT,
                 quantity=Decimal("0.001"), price=Decimal("50000"),
                 time_in_force=TimeInForce.GTC)


# --------------------------------------------- 1) ağ hatası → bilinmiyor, tek deneme
def test_bybit_ag_hatasinda_ikinci_gonderim_yok_ve_durum_bilinmiyor(bybit_ortam):
    ex, fx, defter = bybit_ortam
    fx.cevap = TimeoutError("timed out")

    r1 = asyncio.run(ex.place_order(_order()))

    assert r1.success is False
    assert len(fx.cagrilar) == 1
    son = ed.durumlar(defter)
    assert len(son) == 1
    key, kayit = next(iter(son.items()))
    cid = kayit["client_order_id"]
    assert kayit["state"] == "bilinmiyor"
    assert kayit["venue"] == "bybit" and kayit["symbol"] == "BTCUSDT"
    assert fx.cagrilar[0]["params"]["orderLinkId"] == cid

    # Aynı niyet ikinci kez: otomatik yeniden gönderim YOK.
    r2 = asyncio.run(ex.place_order(_order()))
    assert r2.success is False
    assert isinstance(r2.raw_response, dict) and r2.raw_response.get("duplicate") is True
    assert len(fx.cagrilar) == 1
    assert ed.durum(key, defter)["state"] == "bilinmiyor"


# --------------------------------------------- 2) TTL sonrası TAM BİR resend
def test_bybit_ttl_sonrasi_tam_bir_resend_ayni_orderlinkid(bybit_ortam):
    ex, fx, defter = bybit_ortam
    fx.cevap = TimeoutError("timeout")
    asyncio.run(ex.place_order(_order()))
    kayit = next(iter(ed.durumlar(defter).values()))
    key, cid = kayit["key"], kayit["client_order_id"]

    # TTL geçmedi: resend hakkı yok.
    erken = ed.mutabakat(lambda k, c: {"durum": "yok"}, path=defter, ttl_s=90)
    assert erken["resend"] == []

    # TTL geçti ve borsada emir yok: TEK resend hakkı, aynı client order id.
    gec = ed.mutabakat(lambda k, c: {"durum": "yok"}, path=defter, ttl_s=0)
    assert len(gec["resend"]) == 1
    assert gec["resend"][0]["client_order_id"] == cid

    fx.cevap = None                       # başarılı yanıt
    r2 = asyncio.run(ex.place_order(_order()))
    assert r2.success is True
    assert len(fx.cagrilar) == 2
    assert (fx.cagrilar[0]["params"]["orderLinkId"]
            == fx.cagrilar[1]["params"]["orderLinkId"] == cid)
    assert ed.durum(key, defter)["state"] == "gonderildi"

    # Üçüncü kez gönderim YOK.
    r3 = asyncio.run(ex.place_order(_order()))
    assert r3.success is False
    assert len(fx.cagrilar) == 2


# --------------------------------------------- 3) defter yazılamazsa fail-closed
def test_bybit_defter_yazilamazsa_emir_gonderilmiyor(bybit_ortam, tmp_path,
                                                     monkeypatch):
    ex, fx, _ = bybit_ortam
    engel = tmp_path / "engel"
    engel.write_text("dosya", encoding="utf-8")       # dizin değil → yazılamaz
    monkeypatch.setattr(ed, "PENDING_ORDERS", engel / "pending_orders.jsonl")

    r = asyncio.run(ex.place_order(_order()))

    assert r.success is False
    assert fx.cagrilar == []                          # ağa ÇIKILMADI
    assert "idempotency_defteri_yazilamadi" in str(r.error_message)


# --------------------------------------------- 4) mutabakat gerçek durumu yazar
def test_mutabakat_yoklamasi_bilinmiyor_emri_gercek_durumla_gunceller(
        bybit_ortam, tmp_path, monkeypatch):
    from app.services import koruma_surucusu as ks

    ex, fx, defter = bybit_ortam
    monkeypatch.setattr(ks, "STATE", tmp_path / "koruma.json")
    monkeypatch.setattr(ks, "toparla", lambda **k: {"ok": True})
    fx.cevap = TimeoutError("timeout")
    asyncio.run(ex.place_order(_order()))
    key = next(iter(ed.durumlar(defter)))
    cid = ed.durum(key, defter)["client_order_id"]
    assert ed.durum(key, defter)["state"] == "bilinmiyor"

    cagri: list = []

    def sorgu(k, c):
        cagri.append((k, c))
        return {"durum": "dolduruldu", "filled_qty": 0.001, "order_id": "b-77"}

    rapor = ks.tek_tur(emir_sorgu=sorgu, state_path=defter)

    assert cagri == [(key, cid)]
    assert rapor["mutabakat"]["cozulen"] == 1
    assert rapor["mutabakat"]["resend"] == []
    son = ed.durum(key, defter)
    assert son["state"] == "dolduruldu"
    assert son["filled_qty"] == 0.001 and son["order_id"] == "b-77"


# --------------------------------------------- 5) periyodik sürücü bağlı
def test_periyodik_surucu_varsayilan_emir_sorgusuyla_mutabakat_yapar(
        bybit_ortam, tmp_path, monkeypatch):
    from app.services import koruma_surucusu as ks
    import ui.oco as oco

    ex, fx, defter = bybit_ortam
    monkeypatch.setattr(ks, "STATE", tmp_path / "koruma.json")
    monkeypatch.setattr(ks, "toparla", lambda **k: {"ok": True})
    monkeypatch.setattr(oco, "acik_bracketler", lambda *a, **k: {})
    fx.cevap = TimeoutError("timeout")
    asyncio.run(ex.place_order(_order()))
    key = next(iter(ed.durumlar(defter)))
    cid = ed.durum(key, defter)["client_order_id"]

    cagrilar: list = []

    def sahte_sorgu(k, c):
        cagrilar.append((k, c))
        return {"durum": "acik", "order_id": "b-5"}

    monkeypatch.setattr(ks, "varsayilan_emir_sorgu", sahte_sorgu)

    # Üretim yolu: main → guvenli_tur → tur → tek_tur (emir_sorgu dışarıdan
    # verilmediği halde sürücü varsayılan sorguyu bağlar).
    rapor = ks.tur(state_path=defter)

    assert cagrilar == [(key, cid)]
    assert rapor["mutabakat"].get("atlandi") is None
    assert rapor["mutabakat"]["cozulen"] == 1
    assert ed.durum(key, defter)["state"] == "gonderildi"


# --------------------------------------------- 6) varsayılan sorgu eşlemesi
def test_varsayilan_emir_sorgusu_bybit_durumunu_esler_ve_hata_resend_vermez(
        bybit_ortam, monkeypatch):
    from app.services import koruma_surucusu as ks

    ex, fx, defter = bybit_ortam
    fx.cevap = TimeoutError("timeout")
    asyncio.run(ex.place_order(_order()))
    kayit = next(iter(ed.durumlar(defter).values()))
    key, cid = kayit["key"], kayit["client_order_id"]

    gorulen: list = []

    class SahteSorguEx:
        CATEGORY = "spot"
        REALTIME_PATH = "/v5/order/realtime"
        ORDER_HISTORY_PATH = "/v5/order/history"

        def __init__(self):
            self.basarili = True

        def _configured(self):
            return True

        def _symbol(self, s):
            return "".join(ch for ch in str(s).upper() if ch.isalnum())

        def _request(self, path, params=None, *, signed=False, method="GET", **kw):
            gorulen.append((path, dict(params or {}), method))
            if self.basarili:
                return True, {"retCode": 0, "result": {"list": [
                    {"orderId": "b-7", "orderLinkId": cid,
                     "orderStatus": "Filled", "cumExecQty": "0.001"}]}}
            return False, "Baglanti hatasi (TimeoutError)"

    sahte = SahteSorguEx()
    monkeypatch.setattr(ks, "_bybit_exchange", lambda: sahte)

    cevap = ks.varsayilan_emir_sorgu(key, cid)
    assert cevap == {"durum": "dolduruldu", "filled_qty": 0.001,
                     "order_id": "b-7"}
    assert gorulen[0] == ("/v5/order/realtime",
                          {"category": "spot", "symbol": "BTCUSDT",
                           "orderLinkId": cid}, "GET")

    # Sorgu hatası "yok" DEĞİLDİR → TTL geçse bile resend hakkı doğmaz.
    sahte.basarili = False
    assert ks.varsayilan_emir_sorgu(key, cid) == {"durum": "hata"}
    mut = ed.mutabakat(ks.varsayilan_emir_sorgu, path=defter, ttl_s=0)
    assert mut["resend"] == []
    assert ed.durum(key, defter)["state"] == "bilinmiyor"
