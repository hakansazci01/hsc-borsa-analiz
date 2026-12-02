# -*- coding: utf-8 -*-
"""Kullanıcıya net çalışma bilgisi veren durum sayfası."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app_pages" / "sistem_durumu.py"


def test_status_page_has_clear_proof_sections():
    text = PAGE.read_text(encoding="utf-8")
    for needed in ("SİSTEM ÇALIŞIYOR", "Neler çalışıyor?", "Neler test edildi?",
                   "Ne test edilmedi", "Bu menüdeki seçenekler",
                   "Son kurgusal işlemler", "NO-GO"):
        assert needed in text


def test_bot_status_light_and_paper_button():
    text = (ROOT / "app_pages" / "bot_durumu.py").read_text(encoding="utf-8")
    for needed in ('"ÇALIŞIYOR" if procs_ok else "DURDU"', "BOT {text}",
                   "GÜVENLİK FRENİ", "HALT'I KALDIR",
                   "Gerçek emir: KAPALI", "Kağıt modda botu başlat",
                   "Teknik ayrıntılar"):
        assert needed in text
    # Düğme yalnızca kurgusal motoru açar; gerçek emir kilitlerine dokunmaz.
    assert "save_config(True" in text
    assert "enable_real" not in text


def test_page_registered_in_navigation_and_readme():
    nav = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/sistem_durumu.py" in nav
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "SİSTEM DURUMU" in readme
