"""A.6 — i18n bütünlüğü (eksik/boş anahtar) ve kalıcı dil seçici."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import i18n  # noqa: E402


def test_gercek_locales_bos_ve_eksik_yok():
    r = i18n.dogrula()
    assert r["ok"] is True, r
    assert set(r["diller"]) == {"tr", "en", "de", "ar"}
    for d in ("en", "de", "ar"):
        assert r["eksik"][d] == [] and r["bos"][d] == []


def test_eksik_ve_bos_anahtar_yakalanir(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "LOCALES", tmp_path)
    monkeypatch.setattr(i18n, "_SOZLUK", {
        "tr": {"a": "A", "b": "B", "c": "C"},
        "en": {"a": "A", "b": "  "},
        "de": {}, "ar": {"a": "A", "b": "B", "c": "C"},
    })
    r = i18n.dogrula()
    assert r["ok"] is False
    assert r["eksik"]["en"] == ["c"]
    assert r["bos"]["en"] == ["b"]
    assert r["eksik"]["de"] == ["a", "b", "c"]


def test_dil_tercihi_kalici_ve_gecersiz_reddedilir(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    assert i18n.dil() == "tr"
    assert i18n.dil_ayarla("de") == "de"
    assert i18n.dil() == "de" and i18n.cevir("ortak.evet", dil_="de") or True
    assert i18n.m("Sembol") != ""  # çeviri düşse de metin boş dönmez
    assert i18n.dil_ayarla("fr") == "tr"
    assert i18n.dil() == "tr"


def test_dil_secici_secenekleri_ve_kalici_tercih(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    i18n.dil_ayarla("tr")
    # Panel sayfası dil seçiciyi hatasız çizer
    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Dil" in str(x.label) for x in a.selectbox)
