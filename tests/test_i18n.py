"""F0 i18n altyapısı testleri (ağ yok, emir yok)."""
from __future__ import annotations

import json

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
    assert i18n.cevir("yok", dil_="en") == "yok"  # anahtarın kendisi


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
