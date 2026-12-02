# -*- coding: utf-8 -*-
"""::DEV84 — F5/yenilemede oturum korunur, kullanıcı sayfasında kalır."""
from __future__ import annotations

import time
from pathlib import Path

from ui import session_persistence as sp

ROOT = Path(__file__).resolve().parent.parent
COOKIES = {"ajs_anonymous_id": "stabr-numara-123"}


def test_browser_key_is_stable_and_fail_closed():
    a = sp.browser_key(COOKIES)
    b = sp.browser_key(dict(COOKIES))
    assert a == b and len(a) == 16
    assert sp.browser_key({}) is None
    assert sp.browser_key(None) is None or isinstance(sp.browser_key(None), str)


def test_persist_restore_and_clear(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "STORE", tmp_path / "sessions.json")
    monkeypatch.setattr(sp.auth, "_load_accounts", lambda: {"kullanici1": {}})
    assert sp.persist("kullanici1", cookies=COOKIES) is True
    state: dict = {}
    assert sp.restore(COOKIES, state) is True
    assert state["user"] == "kullanici1"
    assert "guest_read_only" not in state

    sp.clear(COOKIES)
    state2: dict = {}
    assert sp.restore(COOKIES, state2) is False
    assert state2 == {}


def test_guest_restore_and_expiry(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "STORE", tmp_path / "sessions.json")
    sp.persist("misafir", guest=True, cookies=COOKIES)
    state: dict = {}
    assert sp.restore(COOKIES, state) is True
    assert state["user"] == "misafir" and state["guest_read_only"] is True

    rows = sp._load()
    key = sp.browser_key(COOKIES)
    rows[key]["ts"] = time.time() - sp.TTL_SEC - 10
    sp._save(rows)
    expired: dict = {}
    assert sp.restore(COOKIES, expired) is False
    assert expired == {}


def test_unknown_user_is_not_restored(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "STORE", tmp_path / "sessions.json")
    sp.persist("sahte_kullanici", cookies=COOKIES)
    state: dict = {}
    assert sp.restore(COOKIES, state) is False
    assert state == {}


def test_main_entry_wiring():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "session_persistence" in src
    assert src.index("_session.restore()") < src.index("if not st.session_state.user")
    assert "_session.persist(st.session_state.user)" in src
    assert '_session.persist("misafir", guest=True)' in src
    assert "_session.clear()" in src
