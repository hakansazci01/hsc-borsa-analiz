"""2.3 — Oturum çerezi güvenliği."""
from __future__ import annotations

from ui.oturum_guvenligi import OturumDeposu, cerez_ayristir


def test_cerez_bayraklari():
    d = OturumDeposu()
    c = d.cerez("abc")
    assert "HttpOnly" in c and "SameSite=Strict" in c and "Secure" not in c
    assert "Secure" in d.cerez("abc", https=True)
    assert "Max-Age=0" in d.silme_cerezi(https=True)


def test_giriste_yeni_kimlik():
    d = OturumDeposu()
    a, b = d.giris("ali"), d.giris("ali")
    assert a != b and d.dogrula(a)["kullanici"] == "ali"


def test_cikista_sunucu_gecersiz_kilar():
    d = OturumDeposu()
    sid = d.giris("ayse")
    d.cikis(sid)
    assert d.dogrula(sid) is None


def test_eski_ceerez_reddedilir_ve_ttl():
    d = OturumDeposu()
    sid = d.giris("veli")
    d.cikis(sid)
    assert d.dogrula(sid) is None and d.dogrula("uydurma") is None
    d2 = OturumDeposu(ttl_sn=0)
    s2 = d2.giris("x")
    assert d2.dogrula(s2) is None


def test_cerez_ayristirma():
    assert cerez_ayristir("a=1; hsc_oturum=xyz; b=2") == "xyz"
    assert cerez_ayristir(None) is None and cerez_ayristir("a=1") is None
