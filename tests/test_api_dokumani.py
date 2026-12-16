"""4.4 — API dokümanı."""
from __future__ import annotations

from pathlib import Path

from scripts import api_dokumani as ad


def test_uclar_koddan_gercek():
    us = ad.uclar()
    yollar = {(u["yontem"], u["yol"]) for u in us}
    assert ("GET", "/health") in yollar and ("GET", "/app/version") in yollar
    assert ("POST", "/mobile_auth/login") in yollar
    assert len(us) >= 20


def test_dokuman_eslesir_ve_sir_yok():
    md = ad.markdown()
    kok = Path(__file__).resolve().parent.parent
    assert md == (kok / "docs" / "API_DOKUMANI.md").read_text(encoding="utf-8")
    low = md.lower()
    for yasak in ("password_hash", "api_secret", "admin_master"):
        assert yasak not in low
