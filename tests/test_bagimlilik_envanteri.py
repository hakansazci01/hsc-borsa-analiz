"""2.2 — Bağımlılık envanteri."""
from __future__ import annotations

from scripts.bagimlilik_envanteri import markdown, topla


def test_envanter_requirements_ve_pubspec_kapsar():
    d = topla()
    assert d["requirements.txt"] and d["app/pubspec.yaml"]
    md = markdown()
    assert "requirements.txt" in md and "firebase_core" in md
    assert "Tarama yapılamadı" in md


def test_dokuman_guncel_ve_paket_kurulmadi():
    from pathlib import Path
    kok = Path(__file__).resolve().parent.parent
    doc = (kok / "docs" / "BAGIMLILIK_ENVANTERI.md").read_text(encoding="utf-8")
    assert doc == markdown()
    assert "fl_chart" in doc and "pip-audit" in doc
