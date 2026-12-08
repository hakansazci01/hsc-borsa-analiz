"""AppTest: giriş + app_pages/ altındaki TÜM sayfalar (CI için).

Sayfa listesi sabitlenmez; her yeni sayfa otomatik dahil edilir (şu an 26).
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import auth
from ui.core import default_settings

ROOT = Path(__file__).resolve().parent.parent
PAGES = [p.stem for p in sorted((ROOT / "app_pages").glob("*.py"))
         if not p.name.startswith("__")]
# ::DEV189 — xdist worker'ları aynı accounts.json'a yazıyordu; süreç bazlı
# benzersiz kullanıcı ile silme/kayıt yarışı kalkar.
USER = f"ci_test_{os.getpid()}"


def _setup() -> dict:
    with contextlib.suppress(Exception):
        auth.delete_account(USER)
    auth.register(USER, "CiPass12345")
    return default_settings()


def _teardown() -> None:
    with contextlib.suppress(Exception):
        auth.delete_account(USER)


def test_all_pages() -> None:
    settings = _setup()
    try:
        entry = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=120)
        entry.run()
        assert not entry.exception, entry.exception

        for name in PAGES:
            app = AppTest.from_file(str(ROOT / "app_pages" / f"{name}.py"), default_timeout=180)
            app.session_state["user"] = USER
            app.session_state["settings"] = settings
            app.session_state["settings_owner"] = USER
            app.session_state["selected_symbol"] = settings.get("symbols", ["THYAO"])[0]
            app.run()
            assert not app.exception, f"{name}: {app.exception}"
    finally:
        _teardown()
