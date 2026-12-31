"""F0 i18n altyapısı testleri (ağ yok, emir yok)."""
from __future__ import annotations

import json
import pathlib

import pytest

from ui import i18n


def test_varsayilan_turkce():
    assert i18n.dil() == "tr"
    assert i18n.cevir("ortak.evet") == "Evet"


def test_dil_degistir_kalici(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    assert i18n.dil_ayarla("en") == "en"
    assert json.loads((tmp_path / "dil.json").read_text(encoding="utf-8"))["dil"] == "en"
    assert i18n.dil() == "en"
    assert i18n.cevir("ortak.evet") == "Yes"
    # geçersiz dil → varsayılan
    assert i18n.dil_ayarla("xx") == "tr"


def test_eksik_ceviri_turkceye_duser(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    monkeypatch.setattr(i18n, "_SOZLUK", {
        "tr": {"a": "A-TR", "b": "B-TR"},
        "en": {"a": "A-EN"},
    })
    assert i18n.cevir("a", dil_="en") == "A-EN"
    assert i18n.cevir("b", dil_="en") == "B-TR"   # Türkçeye düşer
    assert i18n.cevir("tamamen_olmayan_anahtar_xyz", dil_="en") == \
        "tamamen_olmayan_anahtar_xyz"  # anahtarın kendisi


def test_yerlesik_sozluk_uzerine_birlesir(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "LOCALES", tmp_path)
    (tmp_path / "en.json").write_text(json.dumps({"ortak.evet": "Yep", "yeni": "New"}),
                                     encoding="utf-8")
    s = i18n.sozluk("en")
    assert s["ortak.evet"] == "Yep"
    assert s["yeni"] == "New"
    assert "ortak.hayir" in s  # yerleşik korunur


def test_bicimleme_ve_bozuk_bicim():
    assert i18n.cevir("panel.giris", kullanici="hakan") == "Hoş geldin, hakan"
    # eksik parametre → ham metin döner, çökmez
    assert i18n.cevir("panel.giris") == "Hoş geldin, {kullanici}"


def test_kapsam_eksikleri_bildirir(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "LOCALES", tmp_path)
    monkeypatch.setattr(i18n, "_SOZLUK", {
        "tr": {"a": "A", "b": "B", "c": "C"},
        "en": {"a": "A"},
    })
    k = i18n.kapsam()
    assert k["eksik"]["en"] == ["b", "c"]


def test_m_serbest_metin_ve_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    i18n.dil_ayarla("en")
    assert i18n.m("Sembol") == "Symbol"
    # sözlükte olmayan metin aynen döner (Türkçe davranış bozulmaz)
    assert i18n.m("Bu metin yok") == "Bu metin yok"


def test_yardim_metinleri_ingilizce_kapsamda(tmp_path, monkeypatch):
    """Tüm tooltip metinlerinin İngilizcesi locales/en.json içinde olmalı."""
    from ui import help_texts

    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    i18n.dil_ayarla("en")
    en = i18n.sozluk("en")
    eksik = sorted(k for k, v in help_texts.TOOLTIPS.items() if v not in en)
    assert eksik == [], f"İngilizcesi eksik tooltip: {eksik}"
    assert help_texts.h("max_drawdown").startswith("Largest percentage drop")
    assert help_texts.h("bilinmeyen") == ""


SAYFALAR = sorted(p.stem for p in (
    pathlib.Path(__file__).resolve().parent.parent
    / "app_pages").glob("*.py"))


@pytest.mark.parametrize("sayfa", SAYFALAR)
def test_sayfa_metinleri_ingilizce_kapsamda(sayfa):
    """i18n.m ile sarmalanan her sayfa metninin İngilizcesi olmalı."""
    import ast
    import pathlib

    yol = (pathlib.Path(__file__).resolve().parent.parent
           / "app_pages" / f"{sayfa}.py")
    agac = ast.parse(yol.read_text(encoding="utf-8"))
    anahtarlar = set()
    for d in ast.walk(agac):
        if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                and d.func.attr == "m" and d.args
                and isinstance(d.args[0], ast.Constant)
                and isinstance(d.args[0].value, str)
                and ((isinstance(d.func.value, ast.Name)
                      and d.func.value.id == "i18n")
                     or (isinstance(d.func.value, ast.Attribute)
                         and d.func.value.attr == "i18n"))):
            anahtarlar.add(d.args[0].value)
    eksik = sorted(k for k in anahtarlar if k not in i18n.sozluk("en"))
    assert anahtarlar, f"{sayfa}: hiç i18n.m kullanılmamış"
    assert eksik == [], f"{sayfa}: İngilizcesi eksik: {eksik}"


def test_de_ar_dilleri_etkin():
    """F5: panelde de/ar seçilebilir ve çekirdek metinler çevrilmiştir."""
    assert set(i18n.DILLER) == {"tr", "en", "de", "ar"}
    for dil in ("de", "ar"):
        s = i18n.sozluk(dil)
        assert s.get("Ayarları kaydet") not in (None, "Ayarları kaydet")
        assert s.get("dil.secim")
    assert i18n.cevir("Ayarları kaydet", dil_="ar") != "Ayarları kaydet"
