# -*- coding: utf-8 -*-
"""::DEV121 — alarm özeti telefonda tek satır, PC'de üç kart."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
USER = "qa_alert_summary"


def test_mobile_summary_is_single_line():
    try:
        auth.register(USER, "SummaryTest123")
    except Exception:
        pass
    try:
        app = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"),
                                default_timeout=180)
        app.query_params["device"] = "mobil"
        app.session_state["user"] = USER
        app.session_state["settings"] = {}
        app.session_state["settings_owner"] = USER
        app.session_state["selected_symbol"] = "BTC_TRY"
        app.run()
        assert not app.exception, app.exception
        captions = [c.value for c in app.caption]
        assert any("Bekleyen alarm:" in c and "Kontrol:" in c
                   for c in captions)
        labels = [m.label for m in app.metric]
        assert "Bekleyen alarm" not in labels  # üç kart mobilde yok
    finally:
        try:
            auth.delete_account(USER)
        except Exception:
            pass
