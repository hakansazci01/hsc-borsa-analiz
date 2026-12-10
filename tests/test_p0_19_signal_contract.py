"""P0-19 — SİNYAL SÖZLEŞMESİ: zincirin her adımı tek tipli yapıyı doğrular.

Kapsam: alan bazı ret kodları, veri tazeliği (bayat/gelecek ``ts``), denetim
kaydı, üretici → portföy → risk → emir kapısı uç-uca.

Ağ çağrısı YOK (mock); ``users/`` yazımı yok; canlı bayrak açılmaz.
"""

from __future__ import annotations

import time
from dataclasses import replace

import pytest

from borsa_bot import risk as br_risk
from borsa_bot import signals as br_signals
from borsa_bot.exchanges.binance_tr import BinanceTRExchange
from borsa_bot.portfolio import Portfolio
from ui import order_gateway as gw
from ui import sinyal_sozlesmesi as ss

TS = time.time()


def _sinyal(**over: object):
    temel = dict(symbol="BTC_TRY", side=ss.Side.BUY, qty=1.5, price=100.0,
                 strategy="tr_scalper", ts=time.time(), reason="rsi", confidence=0.8)
    temel.update(over)
    return ss.Sinyal(**temel)  # type: ignore[arg-type]


def _ham(sinif: str = "BUY", score: float = 3.0) -> dict:
    return {"signal": sinif, "score": score, "last_close": 100.0,
            "rsi": 55.0, "details": {"RSI": "Nötr"}}


# ----------------------------------------------------- 1) mutlu yol
def test_gecerli_sinyal_emre_donusur():
    s = br_signals.sinyal_olustur(_ham("BUY", 3.0), symbol="btc-try", qty=1.5,
                                  price=100.0, strategy="tr_scalper", ts=time.time())

    assert isinstance(s, ss.Sinyal) and s.schema == ss.SCHEMA
    assert s.symbol == "BTC_TRY" and s.side is ss.Side.BUY
    assert s.confidence == pytest.approx(0.6)
    assert ss.dogrula(s)["ok"] is True
    assert ss.dogrula(s)["reason_code"] == "gecerli"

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
    assert hata.value.kod == "miktar_gecersiz"

    sonuc = ss.dogrula({"symbol": "BTC_TRY", "side": "BUY", "qty": 1})
    assert sonuc["ok"] is False and sonuc["reason_code"] == "strateji_gecersiz"
    assert sonuc["kategori"] == "sozlesme_ihlali" and sonuc["alan"] == "strategy"


@pytest.mark.parametrize("alan,deger", [
    ("qty", "1.5"), ("qty", True), ("price", "100"), ("price", False),
    ("ts", "1764000000"), ("confidence", "0.5"),
])
def test_str_sayi_ve_bool_reddedilir(alan, deger):
    s = replace(_sinyal(), **{alan: deger})  # bozuk tip enjeksiyonu

    sonuc = ss.dogrula(s)
    assert sonuc["ok"] is False and sonuc["alan"] == alan
    assert sonuc["reason_code"] == ss.ALAN_KODU[alan]
    assert sonuc["kategori"] == "sozlesme_ihlali"


@pytest.mark.parametrize("qty", [0, -1, 0.0, float("nan"), float("inf")])
def test_gecersiz_qty_reddedilir(qty):
    sonuc = ss.dogrula(_sinyal(qty=qty))
    assert sonuc["ok"] is False and sonuc["alan"] == "qty"
    assert sonuc["reason_code"] == "miktar_gecersiz"


@pytest.mark.parametrize("side", ["ALIM", "", None, 7, True])
def test_gecersiz_side_reddedilir(side):
    sonuc = ss.dogrula(replace(_sinyal(), side=side))
    assert sonuc["ok"] is False and sonuc["alan"] == "side"
    assert sonuc["reason_code"] == "taraf_gecersiz"


def test_gecersiz_fiyat_reddedilir():
    for fiyat in (0, -5, float("nan")):
        sonuc = ss.dogrula(_sinyal(price=fiyat))
        assert sonuc["ok"] is False and sonuc["alan"] == "price"
        assert sonuc["reason_code"] == "fiyat_gecersiz"


def test_her_zorunlu_alanin_ret_kodu_ayri():
    """Her alan kendi sabit ret kodunu verir (P0-15 üslubu kanonik liste)."""
    bozuk = {
        "schema": "hsc.signal/9",
        "symbol": "BTCUSDT",
        "side": "ALIM",
        "qty": "1.5",
        "price": "100",
        "strategy": "",
        "ts": 0.0,
        "reason": 123,
        "confidence": "0.5",
        "meta": [],
    }
    for alan, deger in bozuk.items():
        sonuc = ss.dogrula(replace(_sinyal(), **{alan: deger}))
        assert sonuc["ok"] is False, alan
        assert sonuc["alan"] == alan, alan
        assert sonuc["reason_code"] == ss.ALAN_KODU[alan], alan
        assert sonuc["reason_code"] in ss.REASON_CODES, alan

    # Sinyal nesnesi olmayan girdi: genel sözleşme kodu.
    sonuc = ss.dogrula({"symbol": "BTC_TRY"})
    assert sonuc["reason_code"] in ss.REASON_CODES
    assert sonuc["kategori"] == "sozlesme_ihlali"


def test_ret_kodu_listesi_sabit_ve_sirali():
    assert ss.REASON_CODES == (
        "gecerli", "sozlesme_ihlali", "bilinmeyen_sema", "notr_sinyal",
        "veri_bayat", "sembol_gecersiz", "taraf_gecersiz", "miktar_gecersiz",
        "fiyat_gecersiz", "strateji_gecersiz", "zaman_gecersiz",
        "gerekce_gecersiz", "guven_gecersiz", "meta_gecersiz",
    )
    assert set(ss.ALAN_KODU.values()) <= set(ss.REASON_CODES)
    assert set(ss.reason_kodlari()) == set(ss.REASON_CODES)


# --------------------------------------------- 3) veri tazeliği
def test_bayat_sinyal_veri_bayat_koduyla_reddedilir():
    simdi = 1_800_000_000.0
    s = _sinyal(ts=simdi - 3600.0)

    sonuc = ss.dogrula(s, simdi=simdi)
    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_bayat"
    assert sonuc["alan"] == "ts" and "veri_bayat" in sonuc["mesaj"]

    # Sınır ayarlanabilir: 3600 sn yaş, 7200 sn sınırla geçerli.
    assert ss.dogrula(s, simdi=simdi, max_yas_sec=7200.0)["ok"] is True
    # Sınırın kendisi aşılırsa (varsayılan MAKS_YAS_SEC) red.
    assert ss.MAKS_YAS_SEC == 120.0


def test_gelecek_timestamp_reddedilir():
    simdi = 1_800_000_000.0
    sonuc = ss.dogrula(_sinyal(ts=simdi + 600.0), simdi=simdi)
    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_bayat"
    assert "gelecek_timestamp" in sonuc["mesaj"]

    # NTP sapması tolerans içinde kalırsa geçerli.
    assert ss.dogrula(_sinyal(ts=simdi + 5.0), simdi=simdi)["ok"] is True


def test_bayat_sinyal_emir_yuku_uretemez():
    simdi = 1_800_000_000.0
    s = _sinyal(ts=simdi - 10_000.0)
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        ss.emir_yuku(s, tip=None)
    assert hata.value.kod == "veri_bayat"


# ------------------------------------------------ 4) sembol normalizasyonu
@pytest.mark.parametrize("girdi", ["btc_try", " BTC-TRY ", "BTC/TRY", "btc try"])
def test_symbol_normalize_edilir(girdi):
    s = ss.dogrula_ve_al(_sinyal(symbol=girdi))
    assert s.symbol == "BTC_TRY"


@pytest.mark.parametrize("girdi", ["BTCUSDT", "BTC_USDT", "TRY", "BTC_", 5, None])
def test_tr_disi_symbol_reddedilir(girdi):
    sonuc = ss.dogrula(replace(_sinyal(), symbol=girdi))
    assert sonuc["ok"] is False and sonuc["alan"] == "symbol"
    assert sonuc["reason_code"] == "sembol_gecersiz"


# -------------------------------------------------- 5) ondalık hassasiyeti
def test_fiyat_ve_adet_hassasiyeti_tek_yerde():
    assert ss.dogrula(_sinyal(price=10.12345678))["ok"] is True
    sonuc = ss.dogrula(_sinyal(price=10.123456789))
    assert sonuc["ok"] is False and sonuc["alan"] == "price"
    assert sonuc["reason_code"] == "fiyat_gecersiz" and "ondalik" in sonuc["mesaj"]

    qty_sonuc = ss.dogrula(_sinyal(qty=0.000000001))
    assert qty_sonuc["ok"] is False and qty_sonuc["reason_code"] == "miktar_gecersiz"

    yuk = ss.dogrula_ve_al(_sinyal(qty=0.00000001)).emir_niyetine()
    assert yuk["quantity"] == "0.00000001"       # bilimsel gösterim YOK


# --------------------------------------------- 6) zincir adımları bağlı
def test_zincir_risk_bayat_sinyali_yakalar():
    """Risk adımı qty'yi bozarsa (str) sözleşme sonraki adımda RED eder."""
    temiz = br_signals.sinyal_olustur(_ham("BUY"), symbol="BTC_TRY", qty=1.0,
                                      price=100.0, strategy="tr_scalper", ts=time.time())
    bozuk = replace(temiz, qty="1.0")            # tip bozulması

    with pytest.raises(ss.SozlesmeIhlali) as hata:
        bozuk.emir_niyetine()                    # emir yükü ÜRETİLMEZ
    assert hata.value.alan == "qty" and hata.value.kod == "miktar_gecersiz"

    assert ss.dogrula(bozuk)["ok"] is False
    assert ss.dogrula(bozuk)["alan"] == "qty"


def test_zincir_uc_uca_ayni_sozlesme():
    s = br_signals.sinyal_olustur(_ham("BUY", 4.0), symbol="BTC_TRY", qty=1.0,
                                  price=100.0, strategy="tr_scalper", ts=time.time())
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

    assert sonuc["ok"] is False and sonuc["reason_code"] == "miktar_gecersiz"
    assert sonuc["kategori"] == "sozlesme_ihlali" and sonuc["alan"] == "qty"


def test_portfoy_adimi_bayat_sinyali_reddeder():
    portfoy = Portfolio(initial_capital=1_000.0)
    simdi = 1_800_000_000.0
    sonuc = portfoy.niyet_kontrol(_sinyal(ts=simdi - 3600.0), max_positions=1,
                                  simdi=simdi)
    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_bayat"


def test_risk_adimi_sifir_boyutu_reddeder():
    s = _sinyal(price=100.0)
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        br_risk.boyutlandir(s, capital=0.0, risk_pct=0.01, stop_price=95.0)
    assert hata.value.alan == "qty" and hata.value.kod == "miktar_gecersiz"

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
    assert hata.value.alan == "qty" and hata.value.kod == "miktar_gecersiz"


# ------------------------------------------ 7) borsa yükü sözleşmeden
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

    assert sonuc["ok"] is False and sonuc["reason_code"] == "miktar_gecersiz"
    assert sonuc["kategori"] == "sozlesme_ihlali"
    assert sonuc["alan"] == "qty" and "intent_id" not in sonuc


def test_gateway_bayat_sinyali_aga_cikmadan_reddeder(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AĞA ÇIKILDI")

    monkeypatch.setattr("ui.binance_tr_bot._request", boom)
    simdi = time.time()
    sonuc = gw.submit("", "", 0, sinyal=_sinyal(ts=simdi - 3600.0),
                      max_yas_sec=60.0)

    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_bayat"
    assert sonuc["alan"] == "ts"


# --------------------------------------------- 8) denetim kaydı
def test_red_denetime_yazilir(monkeypatch, caplog, tmp_path):
    yazilan: list[tuple] = []

    def fake_append(username, event_type, payload):
        yazilan.append((username, event_type, dict(payload)))
        return True

    monkeypatch.setattr("ui.audit_log.append", fake_append)
    monkeypatch.setattr("ui.audit_log.AUDIT_FILE",
                        str(tmp_path / "hsc_audit.jsonl"))
    portfoy = Portfolio(initial_capital=1_000.0)

    with caplog.at_level("WARNING"):
        sonuc = portfoy.niyet_kontrol(replace(_sinyal(), qty="1"), max_positions=1)

    assert sonuc["reason_code"] == "miktar_gecersiz"
    assert yazilan and yazilan[0][1] == "SIGNAL_CONTRACT_DECISION"
    kayit = yazilan[0][2]
    assert kayit["code"] == "miktar_gecersiz" and kayit["reason"] == "qty"
    assert kayit["source"] == "portfolio.niyet_kontrol"
    # Finansal değer adet/fiyat denetime YAZILMAZ.
    assert "qty" not in kayit and "price" not in kayit
    assert any("SINYAL RED" in r.message for r in caplog.records)


def test_denetime_yaz_mutlak_olmayan_hedefe_dosya_acmaz(monkeypatch):
    cagrildi: list[tuple] = []
    monkeypatch.setattr("ui.audit_log.append",
                        lambda *a, **k: cagrildi.append(a) or True)
    monkeypatch.setattr("ui.audit_log.AUDIT_FILE", "hsc_audit.jsonl")

    assert ss.denetime_yaz({"ok": False, "reason_code": "veri_bayat",
                            "alan": "ts", "symbol": "BTC_TRY"},
                           kaynak="test") is False
    assert cagrildi == []
    # Geçerli karar dosya kaydı üretmez.
    assert ss.denetime_yaz({"ok": True, "reason_code": "gecerli"}, kaynak="t") is False


# ------------------------------------------------------ 9) sürüm + uyarlama
def test_bilinmeyen_sema_fail_closed():
    sonuc = ss.dogrula(replace(_sinyal(), schema="hsc.signal/2"))
    assert sonuc["ok"] is False and sonuc["reason_code"] == "bilinmeyen_sema"
    assert sonuc["alan"] == "schema"


def test_eski_dict_uyarlamadan_gecer():
    s = ss.sozlesmeye({"sembol": "eth-try", "taraf": "SAT", "adet": 2,
                       "strateji": "eski", "zaman": time.time(), "fiyat": 50.0,
                       "not": "yok sayılır"})

    assert s.symbol == "ETH_TRY" and s.side is ss.Side.SELL
    assert s.strategy == "eski" and s.qty == 2.0
    # Sinyal → sözlük → Sinyal simetrik.
    assert ss.sozlesmeye(s.sozluge()) == s


def test_notr_sinyal_emre_donusmez():
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        br_signals.sinyal_olustur(_ham("NEUTRAL", 0.4), symbol="BTC_TRY",
                                  qty=1.0, price=100.0, strategy="t", ts=time.time())
    assert hata.value.kod == "notr_sinyal" and hata.value.alan == "side"


def test_portfoy_eski_str_cagrisi_bozulmadi():
    p = Portfolio(initial_capital=1_000.0)
    assert p.can_open("BTC_TRY", 1) is True
    p.positions["BTC_TRY"] = object()            # tipi önemsiz: anahtar yeter
    assert p.can_open("BTC_TRY", 5) is False


# ---------------------------------------------- 10) sözleşme koruma testi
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
    assert durum["maks_yas_sec"] == ss.MAKS_YAS_SEC
    assert durum["reason_codes"] == list(ss.REASON_CODES)
    # Metin temsili tüm alanları taşır: sessiz alan kaybı yakalanır.
    metin = repr(_sinyal())
    for ad in beklenen:
        assert f"{ad}=" in metin
