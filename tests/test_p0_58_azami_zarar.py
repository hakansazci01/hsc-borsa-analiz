"""P0-58 — tek işlem azami zarar kapısı regresyon testleri."""
from __future__ import annotations

import math

import pytest

from ui import olasilik_motor as m


def test_azami_zarari_asan_islem_engellenir_ve_uyarilir():
    esik = m.azami_zarar_orani()
    assert esik is not None and 0 < esik < 1
    # Giriş: stop mesafesi eşiği aşıyor => engel.
    giris = 100.0
    stop = giris * (1.0 - esik) - 1.0
    sonuc = m.azami_zarar_kontrolu(giris, stop_fiyati=stop)
    assert sonuc["izin"] is False
    assert sonuc["engel"] is True
    assert sonuc["uyari"] is True
    assert sonuc["neden"] == "azami_zarar_asildi"
    # Kapanış: zarar eşiği aşıyor => uyarı; kapatma engellenmez.
    kapanis = m.azami_zarar_kontrolu(giris, cikis_fiyati=stop)
    assert kapanis["izin"] is False
    assert kapanis["uyari"] is True
    assert kapanis["engel"] is False
    assert kapanis["neden"] == "azami_zarar_asildi"


def test_normal_islem_gecer():
    esik = m.azami_zarar_orani()
    assert esik is not None
    # %2 stop mesafesi eşiğin altında => giriş serbest.
    giris = m.azami_zarar_kontrolu(100.0, stop_fiyati=98.0)
    assert giris["izin"] is True and giris["engel"] is False
    assert giris["neden"] == "ok"
    # %1,5 kapanış zararı eşiğin altında => normal.
    kapanis = m.azami_zarar_kontrolu(100.0, cikis_fiyati=98.5)
    assert kapanis["izin"] is True and kapanis["uyari"] is False


@pytest.mark.parametrize("fiyat", [0.0, -1.0, float("inf"), float("nan"), 1e12])
def test_bozuk_fiyat_fail_closed(fiyat):
    # Giriş fiyatı bozuk.
    assert m.azami_zarar_kontrolu(fiyat, stop_fiyati=90.0)["engel"] is True
    # Stop fiyatı bozuk / absürt.
    r = m.azami_zarar_kontrolu(100.0, stop_fiyati=fiyat)
    assert r["izin"] is False and r["engel"] is True
    assert r["neden"] == "bozuk_fiyat"
    # Çıkış fiyatı bozuk; ALGO kaydının ima ettiği negatif çıkış da reddedilir.
    r2 = m.azami_zarar_kontrolu(6.5163, cikis_fiyati=-0.02679072)
    assert r2["izin"] is False and r2["engel"] is True
    assert r2["neden"] == "bozuk_fiyat"


def test_bozuk_sicrama_fail_closed():
    # Mevcut fiyat_saglikli %50 sınırını aşan sıçrama veri hatasıdır.
    r = m.azami_zarar_kontrolu(100.0, cikis_fiyati=10.0)
    assert r["izin"] is False and r["engel"] is True
    assert r["neden"] == "bozuk_fiyat"
    # Önceki fiyattan bozuk sıçrama da reddedilir.
    r2 = m.azami_zarar_kontrolu(100.0, cikis_fiyati=95.0, onceki_fiyat=1000.0)
    assert r2["izin"] is False and r2["engel"] is True


def test_mevcut_stop_akisi_degismez():
    entry = 100.0
    assert m.pozisyon_stopu(entry, 100.0, 100.0, 2.0) == 97.0
    assert m.pozisyon_stopu(entry, 102.0, 103.0, 2.0) == pytest.approx(100.6)
    # zigzag: config.yaml trailing_stop_atr_mult (2026-12-23'te 4.0) — kural
    # degerini acikca vererek test config'e bagimli olmaktan cikarilir.
    assert m.pozisyon_stopu(entry, 110.0, 105.0, 2.0, atr_mult=1.0) \
        == pytest.approx(107.8)
    # Zarar kapısı stop fonksiyonunu değiştirmez.
    once = m.pozisyon_stopu(entry, 110.0, 105.0, 2.0, atr_mult=1.0)
    m.azami_zarar_kontrolu(entry, cikis_fiyati=95.0)
    assert m.pozisyon_stopu(entry, 110.0, 105.0, 2.0, atr_mult=1.0) == once


def test_config_esigi_ve_eksik_esik_fail_closed(monkeypatch):
    import yaml

    risk = yaml.safe_load(open("config.yaml", encoding="utf-8").read())["risk"]
    assert m.azami_zarar_orani() == pytest.approx(float(risk["stop_loss_pct"]))
    # Config eşiği okunamazsa yeni eşik uydurulmaz; kapı fail-closed olur.
    monkeypatch.setattr(m, "azami_zarar_orani", lambda: None)
    r = m.azami_zarar_kontrolu(100.0, cikis_fiyati=95.0)
    assert r["izin"] is False and r["engel"] is True
    assert r["neden"] == "azami_zarar_esigi_yok"
