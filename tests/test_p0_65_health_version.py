"""P0-65 — /health sürüm ucu: git kısa SHA + süreç başlangıç saati."""
from __future__ import annotations

import re
import subprocess
from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import APP_VERSION, STARTED_AT, app

ROOT = Path(__file__).resolve().parent.parent


def test_health_version_ve_baslangic_saati():
    with TestClient(app) as c:
        d1 = c.get("/health").json()
        d2 = c.get("/health").json()
    assert d1["ok"] is True and d1["live_allowed"] is False
    assert d1["version"] == APP_VERSION
    assert re.fullmatch(r"[0-9a-f]{7,40}|unknown", d1["version"])
    # Başlangıç saati "şimdi" değil, süreç başlangıcı: istekler arasında değişmez.
    assert d1["started_at"] == d2["started_at"] == STARTED_AT
    datetime.fromisoformat(STARTED_AT.replace("Z", "+00:00"))


def test_health_version_git_sha_ile_ayni():
    try:
        gercek = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except Exception:
        gercek = ""
    if not gercek:
        assert APP_VERSION == "unknown"
    else:
        assert APP_VERSION == gercek


def test_health_koruma_alanlari_bozulmadi():
    with TestClient(app) as c:
        d = c.get("/health").json()
    assert d["paper_only"] is True
    assert d["live_allowed"] is False
    assert d.get("timestamp")
