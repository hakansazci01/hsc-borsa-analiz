"""Ret günlüğü: neden kaydı, tekilleştirme, bozuk satır, döndürme, 24 saat özeti."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import ret_gunlugu as rg  # noqa: E402


def test_nedenler_dogru_yazilir(tmp_path):
    p = tmp_path / "r.jsonl"
    for i, n in enumerate(rg.NEDENLER):
        r = rg.kaydet(n, sembol=f"S{i}", simdi=1000.0 + i * 400, yol=p)
        assert r["neden"] == n
    assert rg.kaydet("uydurma", simdi=99999, yol=p)["neden"] == "diger"


def test_tekillestirme_ve_sayac(tmp_path):
    p = tmp_path / "r.jsonl"
    rg.kaydet("maliyet", "BTC_TRY", simdi=1000.0, yol=p)
    r2 = rg.kaydet("maliyet", "BTC_TRY", simdi=1100.0, yol=p)
    assert r2["adet"] == 2
    assert len(rg._oku(p)) == 1
    # 5 dk sonra yeni satır
    rg.kaydet("maliyet", "BTC_TRY", simdi=1000.0 + 301, yol=p)
    assert len(rg._oku(p)) == 2


def test_bozuk_satir_atlanir(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("{bozuk}\n", encoding="utf-8")
    assert rg.ozet(yol=p)["kayit_var"] is False
    rg.kaydet("veri_yok", simdi=1.0, yol=p)
    assert rg.ozet(simdi=2.0, yol=p)["kayit"] == 1


def test_bes_mb_dondurme(tmp_path, monkeypatch):
    p = tmp_path / "r.jsonl"
    monkeypatch.setattr(rg, "MAX_BAYT", 10)
    p.write_text("x" * 50 + "\n", encoding="utf-8")
    rg.kaydet("bakim", simdi=1.0, yol=p)
    assert (tmp_path / "r.jsonl.1").exists()


def test_24_saat_suzmesi(tmp_path):
    p = tmp_path / "r.jsonl"
    rg.kaydet("sinyal_yok", simdi=1000.0, yol=p)
    rg.kaydet("borsa_baglantisi", simdi=1000.0 + 90000, yol=p)
    an = 1000.0 + 90000
    o = rg.ozet(simdi=an, yol=p)
    assert o["kayit"] == 1 and "borsa_baglantisi" in o["nedenler"]
    assert "sinyal_yok" not in o["nedenler"]
