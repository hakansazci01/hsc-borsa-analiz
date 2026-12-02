# -*- coding: utf-8 -*-
"""::DEV85 — şerit ve kurulum paneli YALNIZCA ana sayfada görünür.

Ana betik (streamlit_app.py) Streamlit'te HER sayfadan önce çalışır; bu yüzden
içindeki görsel öğeler alt sayfalara sızıyordu. URL yolu ile ana sayfa ayırılır.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_main_page_detection_and_gating():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "st.context.url" in src and "def _is_main_page()" in src
    assert 'path in ("", "/")' in src
    assert src.index("if _is_main_page():") < src.index("_safety()")
    assert src.index("if _is_main_page():") < src.index(
        'mobile_install_panel.render("main_entry")')


def test_subpages_have_no_banner_import():
    for p in sorted((ROOT / "app_pages").glob("*.py")):
        text = p.read_text(encoding="utf-8")
        assert "windows_safety" not in text and "_safety()" not in text
