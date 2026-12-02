# -*- coding: utf-8 -*-
"""::DEV117 — her sayfada paper-only / NO-GO güvencesi görünür."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_global_caption_wiring():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "if not _is_main_page():" in src
    assert "Kurgusal (paper) analiz · Gerçek emir gönderilmez · NO-GO" in src
    # Ana sayfada zaten _safety() var; yinelenmesin.
    assert "if _is_main_page():\n    _safety()" in src
