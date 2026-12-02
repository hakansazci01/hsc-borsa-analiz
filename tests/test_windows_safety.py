"""Meta ::DEV64 — Windows genelinde güvenlik şeridi regresiyon testi."""
from __future__ import annotations

from pathlib import Path

import py_compile

from ui.windows_safety import TEXT

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "app_pages").glob("*.py"))


def test_safety_strip_only_on_main_entry():
    """::DEV83 — kullanıcı talebi: şerit yalnızca ana sayfada görünür."""
    assert len(PAGES) >= 25
    for p in PAGES:
        text = p.read_text(encoding="utf-8")
        assert "windows_safety" not in text, f"{p.name}: şerit hâlâ var"
        assert "_safety()" not in text, f"{p.name}: çağrı hâlâ var"
    main = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "windows_safety" in main and "_safety()" in main


def test_all_pages_compile():
    for p in PAGES:
        py_compile.compile(str(p), doraise=True)  # ::DEV64 çok satırlı import hatası


def test_text_contract():
    assert "PAPER-ONLY" in TEXT
    assert "GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ" in TEXT
    assert "NO-GO" in TEXT
