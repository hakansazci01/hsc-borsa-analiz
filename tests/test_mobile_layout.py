# -*- coding: utf-8 -*-
"""::DEV95 — Streamlit arayüzü telefonda okunur ve dokunulabilir olmalı."""
from __future__ import annotations

from pathlib import Path

from ui import mobile_layout as ml

ROOT = Path(__file__).resolve().parent.parent


def test_mobile_css_contract():
    assert 'display: none !important' in ml.SIDEBAR_HIDDEN
    assert 'position: fixed !important' in ml.SIDEBAR_OPEN
    css = ml.BASE_CSS
    assert '__SIDEBAR__' in css  # duruma göre gizli/açık yer değiştirir
    assert 'flex-wrap: wrap !important' in css  # sütunlar üst üste binmesin
    assert 'min-height: 44px !important' in css
    assert 'max-width: 100% !important' in css
    assert '<script>' not in css  # ham JS yerine Streamlit düğmesi
    assert '.st-key-hscBottomNav' in css
    assert 'min-height: 48px !important' in css
    assert '__EXTRA__' in css
    assert 'color: #cbd5e1 !important' in css  # Lighthouse kontrast bulgusu
    assert len(ml.TEXT_SCALES) == 4 and 1.0 in ml.TEXT_SCALES
    assert '#000 !important' in ml.HIGH_CONTRAST_CSS


def test_streamlit_wiring():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "def _mobile_request()" in src
    assert "initial_sidebar_state=\"collapsed\" if _MOBILE" in src
    assert "_mlayout.inject(bool(" in src
    assert '"mobile_menu_toggle"' in src
    assert '"mobile_menu_close"' in src
    assert 'key="hscBottomNav"' in src
    assert 'st.page_link(' in src
    assert '"mobile_font_up"' in src and '"mobile_font_down"' in src
    assert '"mobile_contrast_toggle"' in src
    assert 'st.query_params["device"] = "mobil"' in src


def test_android_device_cookie():
    src = (ROOT / "app" / "lib" / "full_ui_screen.dart").read_text(
        encoding="utf-8")
    assert "name: 'hsc_device'" in src
    assert "value: 'mobil'" in src
