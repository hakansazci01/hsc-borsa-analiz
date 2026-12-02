# -*- coding: utf-8 -*-
"""::DEV160 — aynı alarm iki kez eklenmez, kullanıcı sade Türkçe uyarılır."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import auth, watch_alerts as wa

ROOT = Path(__file__).resolve().parent.parent
USER = "qa_dup_alert"


def test_duplicate_alert_is_rejected():
    try:
        auth.register(USER, "DupAlert123")
    except Exception:
        pass
    row = wa._all()
    row.pop(USER, None)
    wa._save(row)
    try:
        app = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"),
                                default_timeout=180)
        app.session_state["user"] = USER
        app.session_state["settings"] = {}
        app.session_state["settings_owner"] = USER
        app.session_state["selected_symbol"] = "BTC_TRY"
        app.run()
        app.number_input(key="watch_threshold").set_value(100)
        app.button(key="watch_add").click()
        app.run()
        assert len(wa.snapshot(USER)["alerts"]) == 1

        app.button(key="watch_add").click()
        app.run()
        assert len(wa.snapshot(USER)["alerts"]) == 1
        assert any("Bu alarm zaten var" in str(w.value) for w in app.warning)
    finally:
        try:
            auth.delete_account(USER)
        except Exception:
            pass
        row = wa._all()
        row.pop(USER, None)
        wa._save(row)
