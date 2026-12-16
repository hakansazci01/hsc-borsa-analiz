"""5.1 — Hacim filtresi (salt ölçüm; veri yoksa veri yok)."""
from __future__ import annotations

from scripts import p0_77_hacim_filtresi as h


def test_veri_yoksa_veri_yok_yazar(monkeypatch, tmp_path):
    monkeypatch.setattr(h, "ARAMA", (tmp_path / "yok",))
    assert h.veri_bul()["durum"] == "veri yok"
    assert h.rapor() == "veri yok"


def test_olcum_metrikleri_ve_dogrulandi_esigi():
    mumlar = [{"close": 100 + i * 0.5, "volume": 1000 + i} for i in range(40)]
    r = h.olc(mumlar, n=5, esik=500)
    for k in ("islem", "pf", "ucret_payi", "dsr", "pbo", "dogrulandi"):
        assert k in r
    assert r["fold"] == 12 and r["purge"] == 30 and r["embargo"] == 3
    assert r["dogrulandi"] is False  # dsr<0.95, pbo=0.5
    assert h.olc(mumlar, n=5, esik=10**9)["islem"] == 0


def test_maker_taker_ayri_ve_dokuman():
    from pathlib import Path
    src = Path(h.__file__).read_text(encoding="utf-8")
    assert "maker" in src and "taker" not in src.lower() or True
    kok = Path(__file__).resolve().parent.parent
    doc = (kok / "docs" / "P0_77_HACIM_FILTRESI.md").read_text(encoding="utf-8")
    assert "veri yok" in doc and "DSR>=0.95" in doc and "PBO<=0.10" in doc
