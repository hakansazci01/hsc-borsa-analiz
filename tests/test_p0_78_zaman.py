"""5.2 — Zaman dilimi (salt ölçüm; veri yoksa veri yok)."""
from __future__ import annotations

from pathlib import Path

from scripts import p0_78_zaman_dilimi as z


def test_veri_yok(monkeypatch, tmp_path):
    monkeypatch.setattr(z, "ARAMA", (tmp_path / "yok",))
    assert z.veri_bul()["durum"] == "veri yok" and z.rapor() == "veri yok"


def test_dilim_ayrimi_ve_metrikler():
    isl = [{"saat": 2, "net_pct": 1.0, "tutma_mum": 4}, {"saat": 3, "net_pct": -0.5, "tutma_mum": 2},
           {"saat": 14, "net_pct": 2.0, "tutma_mum": 6}]
    r = z.olc(isl)
    assert r["dilimler"]["gece"]["islem"] == 2 and r["dilimler"]["gece"]["ort_tutma"] == 3.0
    assert r["dilimler"]["ogle"]["islem"] == 1 and r["dilimler"]["aksam"]["islem"] == 0
    assert r["fold"] == 12 and r["purge"] == 30 and r["embargo"] == 3
    assert r["dogrulandi"] is False
    assert z.olc(isl, maker=True)["dilimler"]["gece"]["ucret"] == 0.10


def test_dokuman_esik_dogrulandi_demez():
    kok = Path(__file__).resolve().parent.parent
    doc = (kok / "docs" / "P0_78_ZAMAN_DILIMI.md").read_text(encoding="utf-8")
    assert "veri yok" in doc and "doğrulandı" in doc and "12 fold" in doc
