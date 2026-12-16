"""Bildirim merkezi: ekleme, tekilleştirme, okundu, bozuk dosya, 200 sınırı, maskeleme."""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import bildirimler as bd  # noqa: E402


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(bd, "FILE", tmp_path / "bildirimler.jsonl")
    return tmp_path


def test_ekle_ve_listele(ortam):
    r = bd.ekle("koruma", "tur gecikti", onem="uyari", simdi=1000.0)
    assert r["onem"] == "uyari" and r["okundu"] is False and r["sayi"] == 1
    rows = bd.liste()
    assert len(rows) == 1 and rows[0]["kaynak"] == "koruma"
    assert bd.okunmamis_sayi() == 1


def test_ayni_anahtar_tekilleşir(ortam):
    bd.ekle("x", "ayni", anahtar="k1", simdi=1000.0)
    r2 = bd.ekle("x", "ayni", anahtar="k1", simdi=1100.0)
    assert r2["sayi"] == 2
    assert len(bd.liste()) == 1
    # 5 dk sonra yeni kayıt
    bd.ekle("x", "ayni", anahtar="k1", simdi=1000.0 + 301)
    assert len(bd.liste()) == 2


def test_okundu_isaretle(ortam):
    a = bd.ekle("x", "a", simdi=1.0)
    bd.ekle("x", "b", simdi=2.0)
    assert bd.okundu([a["id"]]) == 1
    assert bd.okunmamis_sayi() == 1
    assert bd.okundu() == 1
    assert bd.okunmamis_sayi() == 0


def test_kritik_okunmamis(ortam):
    bd.ekle("x", "kritik", onem="kritik", simdi=1.0)
    assert len(bd.kritik_okunmamis()) == 1
    bd.okundu()
    assert bd.kritik_okunmamis() == []


def test_bozuk_dosya_cokertmez(ortam):
    (ortam / "bildirimler.jsonl").write_text("{bozuk}\n", encoding="utf-8")
    assert bd.liste() == [] and bd.okunmamis_sayi() == 0
    bd.ekle("x", "yeni", simdi=1.0)
    assert len(bd.liste()) == 1


def test_200_siniri(ortam):
    for i in range(210):
        bd.ekle("x", f"m{i}", anahtar=f"k{i}", simdi=1000.0 + i)
    rows = bd._oku()
    assert len(rows) == bd.MAX_KAYIT == 200
    assert rows[-1]["mesaj"] == "m209"


def test_sir_maskelenir(ortam):
    bd.ekle("kasa", "password=GIZLI123 token: ABC", simdi=1.0)
    ham = (ortam / "bildirimler.jsonl").read_text(encoding="utf-8")
    assert "GIZLI123" not in ham and "ABC" not in ham
    assert "MASKELENDİ" in ham
