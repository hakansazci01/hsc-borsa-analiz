"""2.4 — API giriş doğrulama sıkılaştırma."""
from __future__ import annotations

import pytest

from ui.api_dogrulama import DogrulamaHatasi, dogrula_alanlar, dogrula_metin, dogrula_sayi


def test_nan_sonsuz_negatif_red():
    for x in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(DogrulamaHatasi) as e:
            dogrula_sayi(x, "fiyat")
        assert e.value.kod == "sinir_disi_sayi" and e.value.http == 400
    with pytest.raises(DogrulamaHatasi) as e:
        dogrula_sayi(-1, "miktar", negatif_yasak=True)
    assert e.value.kod == "negatif_sayi"


def test_aralik_ve_tip():
    with pytest.raises(DogrulamaHatasi):
        dogrula_sayi("3", "x")
    with pytest.raises(DogrulamaHatasi):
        dogrula_sayi(True, "x")
    with pytest.raises(DogrulamaHatasi) as e:
        dogrula_sayi(101, "puan", min_=0, max_=100)
    assert e.value.kod == "aralik_disi"
    assert dogrula_sayi(5, "x", min_=0, max_=10) == 5.0


def test_asiri_uzun_metin_ve_bos():
    with pytest.raises(DogrulamaHatasi) as e:
        dogrula_metin("a" * 1001, "not")
    assert e.value.kod == "cok_uzun_metin"
    with pytest.raises(DogrulamaHatasi):
        dogrula_metin("  ", "ad")
    assert dogrula_metin("  abc ", "ad") == "abc"


def test_fazladan_alan_red():
    with pytest.raises(DogrulamaHatasi) as e:
        dogrula_alanlar({"a": 1, "admin": True}, {"a"})
    assert e.value.kod == "fazladan_alan" and "admin" in e.value.mesaj
    assert dogrula_alanlar({"a": 1}, {"a"}) == {"a": 1}


def test_tutarli_turkce_hata_yaniti():
    try:
        dogrula_sayi(float("nan"), "fiyat")
    except DogrulamaHatasi as e:
        y = e.yanit()
    assert y["ok"] is False and y["kod"] and "sayı" in y["mesaj"] and y["hata"] == y["mesaj"]
