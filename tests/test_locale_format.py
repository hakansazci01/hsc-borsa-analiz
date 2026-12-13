"""Yerel biçimlendirme testleri (ağ yok, emir yok)."""
from __future__ import annotations

import datetime as dt

from ui import locale_format as lf


def test_para_dile_gore():
    tr = lf.para(1234.56, "TRY", dil_="tr")
    en = lf.para(1234.56, "TRY", dil_="en")
    de = lf.para(1234.56, "EUR", dil_="de")
    assert tr == "1.234,56 ₺"
    assert en == "₺1,234.56"
    assert "1.234,56" in de and "€" in de
    assert lf.para("x") == "—"
    assert lf.para(1234.56, "TRY", dil_="tr", isaret=True) == "+1.234,56 ₺"
    assert lf.para(-5, "TRY", dil_="tr", isaret=True) == "-5,00 ₺"


def test_para_ondalik_ve_birimler():
    assert lf.para(1000, "TRY", ondalik=0, dil_="tr") == "1.000 ₺"
    assert lf.para(5, "USD", dil_="en").startswith("$")
    assert lf.para(5, "USDT", dil_="en").startswith("USDT")


def test_yuzde():
    assert lf.yuzde(0.1234, dil_="tr") == "%12,3"
    assert lf.yuzde(0.1234, dil_="en") == "12.3%"
    assert lf.yuzde("x") == "—"


def test_tarih_ve_saat_dilimi():
    d = dt.datetime(2026, 12, 12, 15, 30)
    tr = lf.tarih(d, dil_="tr")
    en = lf.tarih(d, dil_="en")
    assert tr != en and "12" in tr and "12" in en
    saatli = lf.tarih(d, saat=True, dil_="tr")
    assert ":" in saatli
    # UTC 12:00 -> İstanbul 15:00 (UTC+3)
    utc = dt.datetime(2026, 12, 12, 12, 0, tzinfo=dt.timezone.utc)
    metin = lf.tarih(utc, saat=True, dilim="Europe/Istanbul", dil_="en")
    assert "3:00" in metin or "15:00" in metin


def test_tarih_cozumleme_ve_fail_soft():
    assert lf.tarih("2026-12-12", dil_="tr")
    assert lf.tarih("2026-12-12 08:05:00", saat=True)
    assert lf.tarih("anlamsiz") == "anlamsiz"
    assert lf.tarih(None) == "—"


def test_analiz_ve_dilim():
    a = lf.analiz()
    assert a["live_allowed"] is False and a["canli_emir"] is False
    assert lf.saat_dilimi("Europe/Berlin") == "Europe/Berlin"
    assert isinstance(lf.saat_dilimi(), str) and lf.saat_dilimi()
