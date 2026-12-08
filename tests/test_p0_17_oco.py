"""P0-17 — OCO / bracket koruması: iki mod da TESTLE kanıtlı.

Ağ çağrıları MOCK (``request_fn`` taklidi); canlı emir yok. ``users/`` yazımı
yok — bracket defteri ve kill-switch/mutabakat durumu conftest tarafından
geçici dizine yönlendirilir.
"""

from __future__ import annotations

import asyncio
import time
from decimal import Decimal
from types import SimpleNamespace

import pytest

from ui import oco
from ui import order_gateway as gw

PHRASE = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {"minQty": 0.001, "stepSize": 0.001, "tickSize": 0.01,
           "minNotional": 10.0}

#: Gerçek Binance TR OCO yanıt şeması (orders[] = bacaklar).
OCO_CEVAP = (True, {"code": 0, "data": {
    "orderListId": 77,
    "contingencyType": "OCO",
    "orders": [
        {"orderId": 501, "clientOrderId": "hedef-1", "price": "110", "stopPrice": "0"},
        {"orderId": 502, "clientOrderId": "stop-1", "price": "0", "stopPrice": "95"},
    ],
}})


class SahteBorsa:
    """request_fn taklidi: (path, payload) çağrılarını kaydeder."""

    def __init__(self, cevap=None):
        self.cagrilar: list[dict] = []
        self.cevap = cevap if cevap is not None else OCO_CEVAP

    def __call__(self, path, params=None, **kw):
        self.cagrilar.append({"path": path, "payload": dict(params or {})})
        return self.cevap


class SahteAdaptor:
    """Adaptör destek matrisi taklidi (features['oco'])."""

    def __init__(self, oco_destek: bool):
        self.exchange_info = SimpleNamespace(features={"oco": bool(oco_destek)})


def _limits(**overrides):
    cfg = {
        "live": True, "armed": True,
        "symbol_whitelist": ["BTC_TRY", "ETH_TRY"],
        "max_order_try": 50.0, "max_notional_try": 50.0, "max_qty": 1000000,
        "price_collar_pct": 1.0, "max_orders_per_minute": 5,
        "min_seconds_between_orders": 1, "session_start": "00:00",
        "session_end": "23:59", "data_max_age_sec": 10,
        "approval_phrase": PHRASE, "max_open_positions": 1,
        "max_exposure_pct": 20,
    }
    cfg.update(overrides)
    return cfg


@pytest.fixture
def armed(monkeypatch, tmp_path):
    """LIVE+ARMED taklidi — ağ YOK; kill-switch ve mutabakat tmp_path'te."""
    from ui import kill_switch as ks
    from ui import order_integrity as oi

    monkeypatch.setattr(gw, "limits", _limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(ks, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "reconciliation_state.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "order_intents.jsonl")
    monkeypatch.setattr(gw, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(gw, "_save_state", lambda d: None)
    monkeypatch.setattr(gw, "_audit", lambda *a, **k: None)
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})
    yield


def _kur(borsa, **kw):
    veri = dict(symbol="BTC_TRY", giris=100.0, stop=95.0, hedef=110.0,
                qty=0.4, yon="BUY", exchange=SahteAdaptor(True),
                mevcut_qty=0.4, filters=FILTERS, request_fn=borsa,
                bar_time=time.time())
    veri.update(kw)
    symbol = veri.pop("symbol")
    return oco.bracket_kur(symbol, veri.pop("giris"), veri.pop("stop"),
                           veri.pop("hedef"), veri.pop("qty"), **veri)


# ------------------------------------------------- 1) geçersiz bracket retleri
@pytest.mark.parametrize("kwargs,sebep", [
    ({"stop": 105.0}, "stop_hedef_yonu_ters"),      # stop girişin üstünde
    ({"hedef": 99.0}, "stop_hedef_yonu_ters"),      # hedef girişin altında
    ({"stop": 110.0, "hedef": 95.0}, "stop_hedef_yonu_ters"),  # ikisi ters
    ({"qty": 0.0}, "qty_pozitif_degil"),
    ({"mevcut_qty": 0.3}, "qty_pozisyonu_asiyor"),  # qty > pozisyon
])
def test_gecersiz_bracket_emir_cikmaz(kwargs, sebep):
    borsa = SahteBorsa()
    sonuc = _kur(borsa, **kwargs)

    assert sonuc["ok"] is False
    assert sonuc["reason_code"] == "bracket_gecersiz"
    assert sebep in sonuc["gerekce"]
    assert borsa.cagrilar == []          # AĞA ÇIKMADI
    assert oco.acik_bracketler() == {}


def test_satis_yonu_dogru_bracket_gecer():
    sonuc = oco.dogrula(100.0, 105.0, 90.0, 0.4, yon="SELL", mevcut_qty=0.4)
    assert sonuc["ok"] is True and sonuc["yon"] == "SELL"


# ------------------------------------------------------ 2) borsa OCO yolu
def test_borsa_oco_tek_cagri_iki_bacak(armed, monkeypatch):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()

    sonuc = _kur(borsa)

    assert sonuc["ok"] is True and sonuc["mod"] == oco.MOD_BORSA
    assert len(borsa.cagrilar) == 1                     # TEK OCO çağrısı
    assert borsa.cagrilar[0]["path"] == "/open/v1/orders/oco"
    payload = borsa.cagrilar[0]["payload"]
    assert payload["price"] == "110" and payload["stopPrice"] == "95"
    assert payload["stopLimitPrice"] == "95" and payload["side"] == 1
    assert [b["order_id"] for b in sonuc["bacaklar"]] == [501, 502]
    assert sonuc["order_list_id"] == 77
    assert oco.status()["borsa"] == 1


def test_bir_bacak_dolunca_digeri_iptal(armed, monkeypatch):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()
    sonuc = _kur(borsa)

    iptaller: list = []

    def iptal(order_id=None, client_order_id=None):
        iptaller.append(order_id)
        return {"ok": True}

    tetik = oco.bacak_doldu(sonuc["anahtar"], taraf="hedef", cancel_fn=iptal)

    assert tetik["ok"] is True and tetik["reason_code"] == "bracket_tetiklendi"
    assert iptaller == [502]            # hedef doldu → STOP bacağı iptal
    assert oco.acik_bracketler() == {}  # bracket kapandı


def test_oco_reddedilirse_kayit_kurulmaz(armed, monkeypatch):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa((False, {"code": -1013, "msg": "PRICE_FILTER"}))

    sonuc = _kur(borsa)

    assert sonuc["ok"] is False and sonuc["reason_code"] == "oco_reddedildi"
    assert oco.acik_bracketler() == {}


def test_adaptor_gercek_oco_ucunu_kullanir(armed):
    from borsa_bot.exchange_base import OrderSide
    from borsa_bot.exchanges.binance_tr import BinanceTRExchange

    ex = object.__new__(BinanceTRExchange)
    cagrilar: list = []

    def req(path, params=None, *, signed=False, method="GET", **kw):
        cagrilar.append((path, dict(params or {}), method))
        return OCO_CEVAP

    ex._request = req
    ex._symbol = lambda s: str(s).upper()
    ex.testnet = False

    ok1, ok2 = asyncio.run(ex.place_oco_order(
        "BTC_TRY", OrderSide.SELL, Decimal("0.4"), Decimal("110"),
        Decimal("95"), filters=FILTERS))

    assert ok1.success is True and ok2.success is True
    path, params, method = cagrilar[0]
    assert path == "/open/v1/orders/oco" and method == "POST"
    assert params["stopPrice"] == "95" and params["price"] == "110"
    assert params["quantity"] == "0.4"
    assert ex.exchange_info.features["oco"] is True


# ------------------------------------------------------ 3) yerel koruma modu
def test_oco_desteklenmiyorsa_yerel_mod(monkeypatch):
    borsa = SahteBorsa()
    sonuc = _kur(borsa, exchange=SahteAdaptor(False))

    assert sonuc["ok"] is True and sonuc["mod"] == oco.MOD_YEREL
    assert borsa.cagrilar == []            # yerel modda emir ÇIKMAZ
    assert "KAYBOLUR" in sonuc["uyari"].upper()
    durum = oco.status()
    assert durum["yerel"] == 1 and durum["borsa"] == 0
    assert "kaybolur" in durum["surec_cokerse"].lower()
    assert "KAYBOLUR" in durum["uyari"].upper()


def test_yerel_stop_tetiklenince_kapatir():
    _kur(SahteBorsa(), exchange=SahteAdaptor(False))
    kapatma: list = []

    def kapat(symbol, qty, fiyat, reason):
        kapatma.append({"symbol": symbol, "qty": qty, "fiyat": fiyat,
                        "reason": reason})
        return {"ok": True}

    sonuc = oco.kontrol("BTC_TRY", 94.0, kapat_fn=kapat)

    assert sonuc["kapatilan"] == 1 and sonuc["hata"] == 0
    assert kapatma[0]["qty"] == 0.4 and kapatma[0]["reason"] == "oco_stop"
    assert oco.acik_bracketler() == {}          # tetiklendi, tekrar denenmez


def test_yerel_hedef_ustunde_tetiklenmez():
    _kur(SahteBorsa(), exchange=SahteAdaptor(False))
    sonuc = oco.kontrol("BTC_TRY", 101.0, kapat_fn=lambda *a: {"ok": True})

    assert sonuc["tetiklenen"] == [] and sonuc["kapatilan"] == 0
    assert oco.status()["yerel"] == 1


def test_yerel_kapatma_basarisizsa_bracket_acik_kalir():
    _kur(SahteBorsa(), exchange=SahteAdaptor(False))
    sonuc = oco.kontrol("BTC_TRY", 90.0,
                        kapat_fn=lambda *a: {"ok": False, "reason_code": "x"})

    assert sonuc["hata"] == 1 and sonuc["kapatilan"] == 0
    assert oco.status()["yerel"] == 1           # sonraki turda yeniden denenir


# ------------------------------------------- 4) kill-switch / HALT davranışı
def test_kill_switch_kapatma_gecer_yeni_giris_engellenir(armed):
    from ui import kill_switch as ks

    ks.engage("test")
    assert ks.is_active() is True
    borsa = SahteBorsa()

    # Kapatma (SELL, risk azaltan): kill-switch ENGELLEMEZ.
    ok, data = gw.send_payload(
        {"symbol": "BTC_TRY", "side": 1, "type": 2, "quantity": "0.4"},
        path=gw.ORDER_PATH, request_fn=borsa, strategy="oco_yerel_kapat",
        symbol="BTC_TRY", reference_price=100.0, reference_age_sec=1.0,
        filters=FILTERS, kapatma=True, koruma=True)
    assert ok is True and len(borsa.cagrilar) == 1

    # Yeni giriş (BUY): kill-switch RED.
    red = gw.submit("BTC_TRY", 0, 0.4, reference_price=100.0,
                    reference_age_sec=1.0, strategy="tr_scalper",
                    session_armed=True, phrase=PHRASE, filters=FILTERS)
    assert red["ok"] is False and red["reason_code"] == "kill_switch"
    assert len(borsa.cagrilar) == 1        # BUY ağa HİÇ çıkmadı


def test_kill_switch_iki_bacak_iptal(armed, monkeypatch):
    from ui import kill_switch as ks

    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()
    _kur(borsa)
    ks.engage("test")

    iptaller: list = []

    def iptal(order_id=None, client_order_id=None):
        iptaller.append(order_id)
        return {"ok": True}

    sonuc = oco.bracket_iptal(reason="kill_switch", cancel_fn=iptal)

    assert sonuc["ok"] is True and sonuc["iptal_edilen"] == 2
    assert sorted(iptaller) == [501, 502]       # HER İKİ bacak iptal
    assert oco.status()["acik"] == 0


# ------------------------------------------------- 5) kısmi dolum + idempotan
def test_kismi_dolumde_bracket_dolan_kadar(armed, monkeypatch):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()

    # 1.0 pozisyonun yalnız 0.3'ü doldu → bracket 0.3 için kurulur.
    sonuc = _kur(borsa, qty=0.3, mevcut_qty=1.0, bar_time="bar-A")
    assert sonuc["ok"] is True
    assert borsa.cagrilar[0]["payload"]["quantity"] == "0.3"

    # Dolan kısım 0 ise (pozisyon yok) bracket KURULMAZ.
    borsa2 = SahteBorsa()
    yok = _kur(borsa2, qty=0.0, mevcut_qty=0.0, bar_time="bar-B")
    assert yok["ok"] is False and yok["reason_code"] == "bracket_gecersiz"
    assert borsa2.cagrilar == []


def test_ayni_bracket_iki_kez_kurulmaz(armed, monkeypatch):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()

    ilk = _kur(borsa)
    ikinci = _kur(borsa)

    assert ilk["ok"] is True
    assert ikinci["ok"] is False and ikinci["duplicate"] is True
    assert ikinci["reason_code"] == "bracket_zaten_var"
    assert len(borsa.cagrilar) == 1             # ikinci kez AĞA ÇIKMADI
    assert oco.status()["acik"] == 1


def test_bracket_p0_15_lot_tik_kurallarina_tabi(armed, monkeypatch):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()

    # Lot adımına uymayan miktar (0.0004) → P0-15 kural motoru reddeder.
    sonuc = _kur(borsa, qty=0.0004, mevcut_qty=1.0, bar_time="bar-C")

    assert sonuc["ok"] is False and sonuc["reason_code"] == "oco_reddedildi"
    assert sonuc["gerekce"] in ("qty_limit", "lot_adedi_gecersiz")


def test_oco_yolu_sabit_ve_gatewayde():
    assert gw.OCO_PATH == "/open/v1/orders/oco"
    assert oco.OCO_PATH == gw.OCO_PATH
