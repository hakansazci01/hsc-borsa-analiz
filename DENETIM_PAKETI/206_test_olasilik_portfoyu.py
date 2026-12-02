# -*- coding: utf-8 -*-
"""::DEV221 — kullanıcıya açık olasılık özelliği; güvenlik kilidi korunur."""
from __future__ import annotations

from pathlib import Path

from ui import core, order_gate

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app_pages" / "olasilik_portfoyu.py"


def test_default_probability_setting_is_off():
    s = core.default_settings()
    assert s["probability"]["enabled"] is False
    assert s["probability"]["risk"] == "Dengeli"


def test_probability_setting_persists_without_opening_gate(tmp_path):
    s = core.default_settings()
    s["probability"] = {"enabled": True, "mode": "Yükselişte tut",
                        "risk": "Atak"}
    target = tmp_path / "settings.json"
    core.save_settings(s, target)
    loaded = core.load_settings(target)
    assert loaded["probability"]["enabled"] is True
    assert loaded["probability"]["risk"] == "Atak"

    gate = order_gate.status()
    assert gate["paper_only"] is True
    assert gate["live_allowed"] is False
    assert gate["edge_go"] is False
    assert gate["verdict"] == "NO-GO"


def test_page_is_registered_and_keeps_nogo_notice():
    text = PAGE.read_text(encoding="utf-8")
    for needed in ("Olasılık Portföyü", "NO-GO",
                   "olasilik_aktif", "CANLI İŞLEM KAPALI"):
        assert needed in text
    nav = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/olasilik_portfoyu.py" in nav
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Olasılık Portföyü" in readme
