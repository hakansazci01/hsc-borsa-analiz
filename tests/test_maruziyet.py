"""Maruziyet tavanı + portföy ısısı testleri (ağ yok, emir yok)."""
from __future__ import annotations

from ui import maruziyet as mz


def _poz(sym, deger, risk=None, **ek):
    p = {"last": deger / 2, "entry": deger / 2, "adet": 2, **ek}
    if risk is not None:
        p["risk_try"] = risk
    return sym, p


def test_isit_hesabi():
    pozisyonlar = dict([_poz("BTC_TRY", 1000, 50), _poz("ETH_TRY", 500, 25)])
    r = mz.isit(pozisyonlar, 10_000)
    assert r["pozisyon_sayisi"] == 2
    assert r["toplam_deger_try"] == 1500
    assert r["toplam_risk_try"] == 75
    assert r["isi_pct"] == 0.75 and r["maruziyet_pct"] == 15.0
    assert r["en_buyuk_sembol_pct"] == 10.0
    assert r["live_allowed"] is False


def test_stop_yoksa_varsayilan_risk():
    _s, p = _poz("X", 1000)
    o = mz.pozisyon_ozet(p)
    assert o["deger_try"] == 1000
    assert o["risk_try"] == 50.0  # %5 varsayılan


def test_micro_stop_kullanilir():
    _s, p = _poz("X", 1000, micro_stop_pct=0.01)
    assert mz.pozisyon_ozet(p)["risk_try"] == 10.0


def test_kontrol_tavanlar():
    pozisyonlar = dict([_poz("A", 4000, 400)])  # 10k sermayede ısı %4
    assert mz.kontrol(pozisyonlar, 10_000, yeni_deger=1000,
                      yeni_risk=200)["izin"] is True
    # ısı tavanı: 4 + 9 = %13 > %12
    r = mz.kontrol(pozisyonlar, 10_000, yeni_risk=900)
    assert r["izin"] is False and r["neden"].startswith("isi_tavani")
    # maruziyet tavanı
    r2 = mz.kontrol(pozisyonlar, 10_000, yeni_deger=6000)
    assert r2["izin"] is False and r2["neden"].startswith("maruziyet_tavani")
    # sembol konsantrasyonu
    r3 = mz.kontrol({}, 10_000, yeni_deger=6000, yeni_risk=10)
    assert r3["izin"] is False and r3["neden"].startswith("sembol_konsantrasyonu")


def test_sermaye_yoksa_fail_closed():
    r = mz.kontrol({}, 0, yeni_deger=10)
    assert r["izin"] is False and r["neden"] == "sermaye_yok"
    assert mz.isit({}, 0)["isi_pct"] is None


def test_analiz():
    a = mz.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False
    assert a["tavanlar"]["isi_pct"] > 0
