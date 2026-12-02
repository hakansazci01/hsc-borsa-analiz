# -*- coding: utf-8 -*-
"""::DEV88 — yönetici, kullanıcıların ne yaptığını ve yetkilerini görür."""
from __future__ import annotations

import json
from pathlib import Path

from ui import admin_panel as ap

ROOT = Path(__file__).resolve().parent.parent


def test_admin_bootstrap_and_roles(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "ADMINS_FILE", tmp_path / "admins.json")
    monkeypatch.setattr(ap.auth, "_load_accounts",
                        lambda: {"ahmet": {"created": "2026-11-01T10:00:00"}})
    assert ap.ensure_admin() is None
    assert ap.is_admin("ahmet") is True
    assert ap.is_admin("misafir") is False
    assert ap.is_admin("biri") is False
    assert ap.role_of("ahmet") == "admin"
    assert ap.role_of("biri") == "user"
    assert ap.role_of("misafir") == "misafir"


def test_admin_user_env_override(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "ADMINS_FILE", tmp_path / "admins.json")
    monkeypatch.setenv("HSC_ADMIN_USER", "patron")
    assert ap.is_admin("patron") is True
    assert ap.is_admin("baska") is False


def test_snapshot_has_no_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "ADMINS_FILE", tmp_path / "admins.json")
    monkeypatch.setattr(ap.auth, "_load_accounts",
                        lambda: {"ahmet": {"created": "2026-11-01", "salt": "SIR",
                                           "hash": "SIR2"}})
    s = ap.snapshot()
    text = json.dumps(s, ensure_ascii=False)
    assert "SIR" not in text and "SIR2" not in text
    assert s["go"] is False and s["verdict"] == "NO-GO"
    assert s["totals"]["users"] == 1
    assert "admin" in s["permissions"] and "misafir" in s["permissions"]


def test_page_gate():
    from streamlit.testing.v1 import AppTest

    page = AppTest.from_file(str(ROOT / "app_pages" / "admin.py"),
                             default_timeout=90)
    page.session_state["user"] = "yetkisiz"
    page.run()
    assert not page.exception, page.exception
    assert any("yalnızca yönetici" in str(e.value) for e in page.error)


def test_page_renders_for_admin(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(ap, "ADMINS_FILE", tmp_path / "admins.json")
    monkeypatch.setattr(ap.auth, "_load_accounts", lambda: {"patron": {}})
    ap._save_admins(["patron"])
    page = AppTest.from_file(str(ROOT / "app_pages" / "admin.py"),
                             default_timeout=90)
    page.session_state["user"] = "patron"
    page.run()
    assert not page.exception, page.exception
    assert any("Yönetim paneli" in str(t.value) for t in page.title)


def test_navigation_adds_admin_page_only_for_admin():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "if _admin.is_admin(user):" in src
    assert '"app_pages/admin.py"' in src
