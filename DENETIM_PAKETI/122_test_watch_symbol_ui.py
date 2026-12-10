"""::DEV122 — kullanıcı izleme listesine YENİ varlık ekleyebiliyor."""
from __future__ import annotations

import contextlib
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import auth
from ui import watch_alerts as wa

ROOT = Path(__file__).resolve().parent.parent
USER = "qa_symbol_ui"


def _app():
    app = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"),
                            default_timeout=180)
    app.session_state["user"] = USER
    app.session_state["settings"] = {}
    app.session_state["settings_owner"] = USER
    app.session_state["selected_symbol"] = "BTC_TRY"
    app.run()
    return app


def test_user_can_add_a_new_symbol():
    with contextlib.suppress(Exception):
        auth.register(USER, "SymbolTest123")
    row = wa._all()
    row.pop(USER, None)
    wa._save(row)
    try:
        app = _app()
        assert not app.exception, app.exception
        app.text_input(key="watch_new_symbol").set_value("SOL_TRY")
        app.button(key="watch_add_symbol").click()
        app.run()
        assert "SOL_TRY" in wa.snapshot(USER)["symbols"]
    finally:
        with contextlib.suppress(Exception):
            auth.delete_account(USER)
        row = wa._all()
        row.pop(USER, None)
        wa._save(row)


def test_invalid_symbol_is_rejected():
    with contextlib.suppress(Exception):
        auth.register(USER, "SymbolTest123")
    row = wa._all()
    row.pop(USER, None)
    wa._save(row)
    try:
        app = _app()
        app.text_input(key="watch_new_symbol").set_value("??")
        app.button(key="watch_add_symbol").click()
        app.run()
        assert wa.snapshot(USER)["symbols"] == []
        assert any("geçerli bir varlık" in str(w.value) for w in app.warning)
    finally:
        with contextlib.suppress(Exception):
            auth.delete_account(USER)
        row = wa._all()
        row.pop(USER, None)
        wa._save(row)
