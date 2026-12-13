"""RTL yerleşim testleri (ağ yok, emir yok)."""
from __future__ import annotations

from ui import rtl


def test_arapca_rtl_diger_diller_ltr():
    assert rtl.rtl_gerekli("ar") is True
    for dil in ("tr", "en", "de"):
        assert rtl.rtl_gerekli(dil) is False


def test_css_yalnizca_rtl_ise():
    ar = rtl.css("ar")
    assert "direction: rtl" in ar and ar.strip().startswith("<style>")
    assert rtl.css("tr") == "" and rtl.css("en") == ""
    assert rtl.css("xx") == ""


def test_uygula_baglam_olmadan_da_calisir():
    r = rtl.uygula("ar")
    assert r["rtl"] is True and r["live_allowed"] is False and r["go"] is False
    assert rtl.uygula("tr")["rtl"] is False
