"""Meta ::DEV33 — telefon kullanım kılavuzu pakette mi, doğru mu?"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_mobile_guide_exists_and_is_clear():
    p = ROOT / "docs" / "MOBIL_KULLANIM_KILAVUZU.md"
    assert p.exists() and p.stat().st_size > 1000
    text = p.read_text(encoding="utf-8")
    for phrase in ("APK", "ipconfig", "8010", "NO-GO", "emir", "Bağlantıyı test et"):
        assert phrase.lower() in text.lower()
    assert "paper_only" in text


def test_guide_in_delivery_package():
    dst = Path("C:/Users/hakan/Desktop/HSC_APP_PAKETI/KULLANIM_KILAVUZU.md")
    if dst.exists():
        text = dst.read_text(encoding="utf-8")
        assert "NO-GO" in text and "ipconfig" in text
