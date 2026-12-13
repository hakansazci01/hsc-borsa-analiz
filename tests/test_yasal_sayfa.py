"""Yasal sayfalar (gizlilik/koşullar) testleri."""
from __future__ import annotations

from ui import yasal_sayfa as ys


def test_sayfa_tr_en():
    tr = ys.sayfa("privacy", "tr")
    en = ys.sayfa("privacy", "en")
    assert "Gizlilik Politikası" in tr and "KVKK/GDPR" in tr
    assert "Privacy Policy" in en and "GDPR" in en
    assert tr != en and "NO-GO" in tr


def test_kosullar_ve_no_go():
    h = ys.sayfa("terms", "en")
    assert "Terms of Use" in h and "NO-GO" in h
    assert "not financial advice" in h
    assert "Investment advice" not in h or "Not investment advice" in h


def test_bilinmeyen_bolum_ve_dil():
    h = ys.sayfa("yok", "xx")
    assert "Gizlilik Politikası" in h  # varsayılan bölüm + TR
    assert ys.dil_sec("en") == "en" and ys.dil_sec("ar") == "tr"


def test_xss_kacisi():
    import ui.yasal_sayfa as mod

    eski = mod.ICERIK["privacy"]["tr"]
    mod.ICERIK["privacy"]["tr"] = [("<script>alert(1)</script>", "<img src=x onerror=alert(1)>")]
    try:
        h = mod.sayfa("privacy", "tr")
        assert "<script>alert(1)</script>" not in h
        assert "&lt;script&gt;" in h and "&lt;img" in h
    finally:
        mod.ICERIK["privacy"]["tr"] = eski


def test_uc_noktasi():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/privacy?dil=en")
        assert r.status_code == 200
        assert "Privacy Policy" in r.text
        t = c.get("/terms")
        assert t.status_code == 200 and "Kullanım Koşulları" in t.text
