"""APK sürüm ucu — uygulama içi güncelleme kontrolü (emir YETKİSİ DEĞİL)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app


def test_app_version_endpoint():
    with TestClient(app) as c:
        r = c.get("/app/version")
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True
    assert d["verdict"] == "NO-GO" and d["live_allowed"] is False
    assert "+" in d["version"]  # pubspec: 1.0.0+1 biçimi
    assert d["apk_url"] == "/apk"
    assert d["apk_sha256"] and d["apk_size"]


def test_app_version_go_iddiasi_yok():
    with TestClient(app) as c:
        d = c.get("/app/version").json()
    assert d.get("go") is not True
