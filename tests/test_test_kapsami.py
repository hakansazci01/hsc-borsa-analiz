"""4.1 — Test kapsamı."""
from __future__ import annotations

from pathlib import Path

from scripts import test_kapsami as tk


def test_modul_ve_test_eslesmesi():
    e = tk.esle()
    assert e["ui/aylik_ozet.py"] and any("test_aylik_ozet" in x for x in e["ui/aylik_ozet.py"])
    assert e["ui/mobil_surum.py"] and any("test_mobil_surum" in x for x in e["ui/mobil_surum.py"])


def test_rapor_icerigi_ve_tutarlilik():
    kok = Path(__file__).resolve().parent.parent
    doc = (kok / "docs" / "TEST_KAPSAMI.md").read_text(encoding="utf-8")
    assert "Kaba kapsam" in doc and "Modül başına test dosyaları" in doc
    assert doc == tk.markdown()


def test_testsiz_liste_ilk_20_ve_oran():
    md = tk.markdown()
    satirlar = [x for x in md.splitlines() if x.startswith("| ") and "`" in x and ".py`" in x]
    assert len(satirlar) >= 1
    e = tk.esle()
    assert sum(1 for v in e.values() if v) >= 10
