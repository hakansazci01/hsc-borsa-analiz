# -*- coding: utf-8 -*-
"""Otonom çalışma anlatımı kullanıcıya açık ve eksiksiz olmalı."""
from __future__ import annotations

from pathlib import Path

from ui import guide_ui

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "OTONOM_CALISMA_KILAVUZU.md"


def test_global_guide_explains_autonomy():
    steps = guide_ui.guide_steps()
    titles = [t for t, _ in steps]
    assert "Otonom çalıştığını doğrula" in titles
    assert "Kurgusal rotasyonu izle" in titles
    assert "Kararı ve sınırı bil" in titles
    body = " ".join(text for _, text in steps)
    for needed in ("ÇALIŞIYOR", "5 dakikada", "NO-GO"):
        assert needed in body


def test_detailed_guide_covers_startup_tracking_and_gate():
    text = DOC.read_text(encoding="utf-8")
    for needed in ("HSC_Bot_Start.bat", "launch_all.py", "HSC_KeepAlive",
                   "BOT DURUMU", "Canlı kurgusal motor", "NO-GO",
                   "DSR ≥ 0,95", "PBO < 0,1", "kalp atışı"):
        assert needed in text
