"""P0-19 — SİNYAL SÖZLEŞMESİ: zincirin her adımı tek tipli yapıyı doğrular.

Ağ çağrısı YOK (mock); ``users/`` yazımı yok; canlı bayrak açılmaz.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from borsa_bot import risk as br_risk
from borsa_bot import signals as br_signals
from borsa_bot.portfolio import Portfolio
from borsa_bot.exchanges.binance_tr import BinanceTRExchange
from ui import order_gateway as gw
from ui import sinyal_sozlesmesi as ss

TS = 1_764_000_000.0


def _sinyal(**over: object):
    temel = dict(symbol="BTC_TRY", side=ss.Side.BUY, qty=1.5, price=100.0,
                 strategy="tr_scalper", ts=TS, reason="rsi", confidence=0.8)
    temel.update(over)
    return ss.Sinyal(**temel)  # type: ignore[arg-type]


def _ham(sinif: str = "BUY", score: float = 3.0) -> dict:
    return {"signal": sinif, "score": score, "last_close": 100.0,
            "rsi": 55.0, "details": {"RSI": "Nötr"}}


# ----------------------------------------------------- 1) mutlu yol
def test_gecerli_sinyal_emre_donusur():
    s = br_signals.sinyal_olustur(_ham("BUY", 3.0), symbol="btc-try", qty=1.5,
                                  price=100.0, strategy="tr_scalper", ts=TS)

    assert isinstance(s, ss.Sinyal) and s.schema == ss.SCHEMA
    assert s.symbol == "BTC_TRY" and s.side is ss.Side.BUY
    assert s.confidence == pytest.approx(0.6)
    assert ss.dogrula(s)["ok"] is True

    yuk = s.emir_niyetine()
    assert yuk == {"symbol": "BTC_TRY", "side": 0, "type": 1,
                   "quantity": "1.5", "price": "100"}
    # Piyasa emri: fiyat alanı YOK, tip 2.
    piyasa = _sinyal(price=None).emir_niyetine()
    assert "price" not in piyasa and piyasa["type"] == 2
    assert _sinyal(side=ss.Side.SELL).emir_niyetine()["side"] == 1


# --------------------------------------------- 2) eksik alan / tip retleri
def test_eksik_alan_reddedilir_alan_adi_ile():
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        ss.sozlesmeye({"symbol": "BTC_TRY", "side": "BUY", "strategy": "s",
                       "ts": TS})          # qty yok
    assert hata.value.alan == "qty" and "zorunlu_alan_eksik" in hata.value.mesaj

    sonuc = ss.dogrula({"symbol": "BTC_TRY", "side": "BUY", "qty": 1})
    assert sonuc["ok"] is False and sonuc["reason_code"] == "sozlesme_ihlali"
    assert sonuc["alan"] in ("strategy", "ts")


@pytest.mark.parametrize("alan,deger", [
    ("qty", "1.5"), ("qty", True), ("price", "100"), ("price", False),
    ("ts", "1764000000"), ("confidence", "0.5"),
])
def test_str_sayi_ve_bool_reddedilir(alan, deger):
    s = replace(_sinyal(), **{alan: deger})  # bozuk tip enjeksiyonu

    sonuc = ss.dogrula(s)
    assert sonuc["ok"] is False and sonuc["alan"] == alan
    assert sonuc["reason_code"] == "sozlesme_ihlali"


@pytest.mark.parametrize("qty", [0, -1, 0.0, float("nan"), float("inf")])
def test_gecersiz_qty_reddedilir(qty):
    sonuc = ss.dogrula(_sinyal(qty=qty))
    assert sonuc["ok"] is False and sonuc["alan"] == "qty"


@pytest.mark.parametrize("side", ["ALIM", "", None, 7, True])
def test_gecersiz_side_reddedilir(side):
    sonuc = ss.dogrula(replace(_sinyal(), side=side))
    assert sonuc["ok"] is False and sonuc["alan"] == "side"


def test_gecersiz_fiyat_reddedilir():
    for fiyat in (0, -5, float("nan")):
        sonuc = ss.dogrula(_sinyal(price=fiyat))
        assert sonuc["ok"] is False and sonuc["alan"] == "price"


# ------------------------------------------------ 3) sembol normalizasyonu
@pytest.mark.parametrize("girdi", ["btc_try", " BTC-TRY ", "BTC/TRY", "btc try"])
def test_symbol_normalize_edilir(girdi):
    s = ss.dogrula_ve_al(_sinyal(symbol=girdi))
    assert s.symbol == "BTC_TRY"


@pytest.mark.parametrize("girdi", ["BTCUSDT", "BTC_USDT", "TRY", "BTC_", 5, None])
def test_tr_disi_symbol_reddedilir(girdi):
    sonuc = ss.dogrula(replace(_sinyal(), symbol=girdi))
    assert sonuc["ok"] is False and sonuc["alan"] == "symbol"


# -------------------------------------------------- 4) ondalık hassasiyeti
def test_fiyat_ve_adet_hassasiyeti_tek_yerde():
    assert ss.dogrula(_sinyal(price=10.12345678))["ok"] is True
    sonuc = ss.dogrula(_sinyal(price=10.123456789))
    assert sonuc["ok"] is False and sonuc["alan"] == "price"
    assert "ondalik" in sonuc["mesaj"]

    qty_sonuc = ss.dogrula(_sinyal(qty=0.000000001))
    assert qty_sonuc["ok"] is False and qty_sonuc["alan"] == "qty"

    yuk = ss.dogrula_ve_al(_sinyal(qty=0.00000001)).emir_niyetine()
    assert yuk["quantity"] == "0.00000001"       # bilimsel gösterim YOK


# --------------------------------------------- 5) zincir adımları bağlı
def test_zincir_risk_bayat_sinyali_yakalar():
    """Risk adımı qty'yi bozarsa (str) sözleşme sonraki adımda RED eder."""
    temiz = br_signals.sinyal_olustur(_ham("BUY"), symbol="BTC_TRY", qty=1.0,
                                      price=100.0, strategy="tr_scalper", ts=TS)
    bozuk = replace(temiz, qty="1.0")            # tip bozulması

    with pytest.raises(ss.SozlesmeIhlali) as hata:
        bozuk.emir_niyetine()                    # emir yükü ÜRETİLMEZ
    assert hata.value.alan == "qty"

    assert ss.dogrula(bozuk)["ok"] is False
    assert ss.dogrula(bozuk)["alan"] == "qty"


def test_zincir_uc_uca_ayni_sozlesme():
    s = br_signals.sinyal_olustur(_ham("BUY", 4.0), symbol="BTC_TRY", qty=1.0,
                                  price=100.0, strategy="tr_scalper", ts=TS)
    portfoy = Portfolio(initial_capital=10_000.0)
    karar = portfoy.niyet_kontrol(s, max_positions=1)
    assert karar["ok"] is True and isinstance(karar["sinyal"], ss.Sinyal)

    boyutlu = br_risk.boyutlandir(karar["sinyal"], capital=10_000.0,
                                 risk_pct=0.01, stop_price=95.0)
    assert isinstance(boyutlu, ss.Sinyal) and boyutlu.qty == pytest.approx(20.0)
    assert boyutlu.meta["risk"]["stop_price"] == 95.0

    yuk = boyutlu.emir_niyetine()
    assert yuk["quantity"] == "20" and yuk["side"] == 0


def test_portfoy_adimi_sozlesmeyi_bozan_sinyali_reddeder():
    portfoy = Portfolio(initial_capital=1_000.0)
    sonuc = portfoy.niyet_kontrol(replace(_sinyal(), qty="1"), max_positions=1)

    assert sonuc["ok"] is False and sonuc["reason_code"] == "sozlesme_ihlali"
    assert sonuc["alan"] == "qty"


def test_risk_adimi_sifir_boyutu_reddeder():
    s = _sinyal(price=100.0)
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        br_risk.boyutlandir(s, capital=0.0, risk_pct=0.01, stop_price=95.0)
    assert hata.value.alan == "qty"

    with pytest.raises(ss.SozlesmeIhlali):
        br_risk.boyutlandir(_sinyal(price=None), capital=1000.0, risk_pct=0.01,
                            stop_price=95.0)


def test_satis_sinyali_pozisyonu_asmaz():
    s = _sinyal(side=ss.Side.SELL, qty=2.0)
    boyutlu = br_risk.boyutlandir(s, capital=1000.0, risk_pct=0.01,
                                 mevcut_qty=2.0)
    assert boyutlu.qty == pytest.approx(2.0)
    # Pozisyonu aşan satış sessizce kırpılmaz — sözleşme RED eder.
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        br_risk.boyutlandir(_sinyal(side=ss.Side.SELL, qty=5.0), capital=1000.0,
                            risk_pct=0.01, mevcut_qty=2.0)
    assert hata.value.alan == "qty"


# ------------------------------------------ 6) borsa yükü sözleşmeden
def test_exchange_payloadi_sozlesmeden_uretilir():
    ex = object.__new__(BinanceTRExchange)
    s = _sinyal()

    assert ex.sinyal_yuku(s) == ss.emir_yuku(s) == s.emir_niyetine()
    with pytest.raises(ss.SozlesmeIhlali):
        ex.sinyal_yuku(replace(s, qty="1.5"))


def test_gateway_sozlesme_ihlalinde_aga_cikmaz(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AĞA ÇIKILDI")

    monkeypatch.setattr("ui.binance_tr_bot._request", boom)
    sonuc = gw.submit("", "", 0, sinyal=replace(_sinyal(), qty="1.5"))

    assert sonuc["ok"] is False and sonuc["reason_code"] == "sozlesme_ihlali"
    assert sonuc["alan"] == "qty" and "intent_id" not in sonuc


# ------------------------------------------------------ 7) sürüm + uyarlama
def test_bilinmeyen_sema_fail_closed():
    sonuc = ss.dogrula(replace(_sinyal(), schema="hsc.signal/2"))
    assert sonuc["ok"] is False and sonuc["reason_code"] == "bilinmeyen_sema"
    assert sonuc["alan"] == "schema"


def test_eski_dict_uyarlamadan_gecer():
    s = ss.sozlesmeye({"sembol": "eth-try", "taraf": "SAT", "adet": 2,
                       "strateji": "eski", "zaman": TS, "fiyat": 50.0,
                       "not": "yok sayılır"})

    assert s.symbol == "ETH_TRY" and s.side is ss.Side.SELL
    assert s.strategy == "eski" and s.qty == 2.0
    # Sinyal → sözlük → Sinyal simetrik.
    assert ss.sozlesmeye(s.sozluge()) == s


def test_notr_sinyal_emre_donusmez():
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        br_signals.sinyal_olustur(_ham("NEUTRAL", 0.4), symbol="BTC_TRY",
                                  qty=1.0, price=100.0, strategy="t", ts=TS)
    assert hata.value.kod == "notr_sinyal" and hata.value.alan == "side"


def test_portfoy_eski_str_cagrisi_bozulmadi():
    p = Portfolio(initial_capital=1_000.0)
    assert p.can_open("BTC_TRY", 1) is True
    p.positions["BTC_TRY"] = object()            # tipi önemsiz: anahtar yeter
    assert p.can_open("BTC_TRY", 5) is False


# ---------------------------------------------- 8) sözleşme koruma testi
def test_sozlesme_alanlari_korunuyor():
    """Alan silinirse/değişirse bu test KIRILIR (sözleşme sabittir)."""
    beklenen = {"schema", "symbol", "side", "qty", "price", "strategy", "ts",
                "reason", "confidence", "meta"}
    assert set(ss.alanlar()) == beklenen
    assert set(ss.ALANLAR) == beklenen
    assert ss.alanlar() == ss.ALANLAR

    durum = ss.status()
    assert durum["schema"] == "hsc.signal/1" and durum["desteklenen"] == ["hsc.signal/1"]
    assert durum["alanlar"] == list(ss.ALANLAR)
    # Metin temsili tüm alanları taşır: sessiz alan kaybı yakalanır.
    metin = repr(_sinyal())
    for ad in beklenen:
        assert f"{ad}=" in metin
