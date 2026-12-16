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


def test_health_version_gercek_bir_commit_sha():
    """APP_VERSION import anındaki HEAD'dir; test sürerken HEAD ilerleyebilir.

    Bu yüzden "şu anki HEAD'e eşit" değil, "gerçek ve HEAD'in atası bir commit"
    doğrulanır (yanlış/eski bir SHA kabul edilmez).
    """
    if APP_VERSION == "unknown":
        return  # git olmayan ortam: bilinçli fallback
    var = subprocess.run(["git", "cat-file", "-e", f"{APP_VERSION}^{{commit}}"],
                         cwd=ROOT, capture_output=True, text=True)
    assert var.returncode == 0, APP_VERSION
    ata = subprocess.run(["git", "merge-base", "--is-ancestor", APP_VERSION, "HEAD"],
                         cwd=ROOT, capture_output=True, text=True)
    assert ata.returncode == 0, f"{APP_VERSION} HEAD'in atası değil"


def test_health_koruma_alanlari_bozulmadi():
    with TestClient(app) as c:
        d = c.get("/health").json()
    assert d["paper_only"] is True
    assert d["live_allowed"] is False
    assert d.get("timestamp")
