"""4.3 — Ölü kod raporu."""
from __future__ import annotations

from pathlib import Path

from scripts import olu_kod as ok


def test_adaylar_yapiya_uygun_ve_kod_silinmedi():
    rows = ok.bul()
    assert isinstance(rows, list)
    for r in rows:
        assert r["ad"] and r["dosya"] and int(r["satir"]) >= 1
        assert (Path(__file__).resolve().parent.parent / str(r["dosya"])).exists()


def test_dokuman_dogrulama_notu_ve_liste():
    md = ok.markdown()
    assert "doğrulama gerekli" in md and "kod silinmez" in md
    assert "| Fonksiyon | Dosya:satır |" in md


def test_kullanilan_fonksiyon_aday_degil():
    adlar = {str(r["ad"]) for r in ok.bul()}
    # testlerde/başka modüllerde çağrılan ortak adlar aday olmamalı
    assert "markdown" not in adlar and "topla" not in adlar
