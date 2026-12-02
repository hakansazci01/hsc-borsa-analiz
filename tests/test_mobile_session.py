# -*- coding: utf-8 -*-
"""::DEV93 — kullanıcı adı/şifre ile imzalı mobil oturum (Android↔Windows)."""
from __future__ import annotations

from pathlib import Path

import pytest

from ui import mobile_session as ms

ROOT = Path(__file__).resolve().parent.parent


def test_login_and_token(tmp_path, monkeypatch):
    monkeypatch.setattr(ms, "SECRET_FILE", tmp_path / "secret")
    monkeypatch.setattr(ms.auth, "_load_accounts",
                        lambda: {"ahmet": {"salt": "x", "hash": "y"}})

    def _ok(u, p):
        return "ahmet"

    monkeypatch.setattr(ms.auth, "login", _ok)
    r = ms.login("ahmet", "sifre")
    assert r["ok"] is True and r["user"] == "ahmet"
    assert ms.verify_token(r["token"]) == "ahmet"
    bad = r["token"][:-1] + ("0" if r["token"][-1] != "0" else "1")
    assert ms.verify_token(bad) is None
    assert ms.verify_token("rastgele") is None


def test_logout_revokes_token(tmp_path, monkeypatch):
    monkeypatch.setattr(ms, "SECRET_FILE", tmp_path / "secret")
    monkeypatch.setattr(ms, "REVOKE_FILE", tmp_path / "revoked.json")
    monkeypatch.setattr(ms.auth, "_load_accounts", lambda: {"ahmet": {}})
    monkeypatch.setattr(ms.auth, "login", lambda u, p: "ahmet")
    token = ms.login("ahmet", "sifre")["token"]
    assert ms.verify_token(token) == "ahmet"
    assert ms.revoke(token) is True
    assert ms.verify_token(token) is None  # çıkış sonrası tekrar giriş YOK


def test_login_failure_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(ms, "SECRET_FILE", tmp_path / "secret")

    def _bad(u, p):
        raise ValueError("yanlis")

    monkeypatch.setattr(ms.auth, "login", _bad)
    r = ms.login("ahmet", "yanlis")
    assert r["ok"] is False and r["verdict"] == "NO-GO"


def test_endpoints(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app

    monkeypatch.setattr(ms, "SECRET_FILE", Path("users/test_mobile_secret"))
    with TestClient(app) as c:
        bad = c.post("/auth/login", json={"username": "yok", "password": "x"})
        v = c.get("/auth/verify?token=gecersiz")
    assert bad.status_code == 200 and bad.json()["ok"] is False
    assert bad.json()["live_allowed"] is False
    assert v.status_code == 200 and v.json()["ok"] is False


def test_streamlit_auto_login_wiring():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "mobile_session" in src and "hsc_token" in src
    assert "_ms.verify_token" in src
