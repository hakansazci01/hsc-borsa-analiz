"""API uç listesi + yetki sınıfı: dar herkese açık liste, mobil uçlarda yetki."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import api_listesi as al  # noqa: E402


def test_her_uc_dokumanda_listeli():
    doc = (ROOT / "docs" / "API_UCLARI.md").read_text(encoding="utf-8")
    for _m, p, _k in al.satirlar():
        assert f"`{p}`" in doc, p


def test_herkese_acik_liste_dar_ve_belgelenmis():
    assert set(al._UZAK_SERBEST) == {"/health", "/auth/login", "/auth/verify", "/apk"}
    for _m, p, k in al.satirlar():
        if k == "herkese açık":
            assert p in al._UZAK_SERBEST


def test_hassas_yollar_herkese_acik_degil():
    for _m, p, k in al.satirlar():
        if any(h in p.lower() for h in al.HASSAS):
            assert k != "herkese açık", p


def test_mobil_uclarin_hepsi_yetki_cagirir():
    src = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    dekorator = src.count('@app.get("/mobile/') + src.count('@app.post("/mobile/')
    # _mobil_yetki: 1 tanım + her uçta 1 çağrı
    assert dekorator >= 4
    assert src.count("_mobil_yetki(") == dekorator + 1
