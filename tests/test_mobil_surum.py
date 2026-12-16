"""1.3 — Mobil sürüm uyumluluğu (Python tarafı)."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import mobil_surum as ms  # noqa: E402


def test_sayisal_karsilastirma_ve_uyari():
    assert ms.yeni_mi("1.0.0+10", "1.0.0+9") is True
    assert ms.yeni_mi("1.0.1", "1.0.0+9") is True
    r = ms.uyumluluk("1.0.0+2", "1.0.1")
    assert r["uyumlu"] is False and "yeni sürümü gerekli" in r["uyari"].lower()
    assert ms.uyumluluk("1.0.1+2", "1.0.1")["uyumlu"] is True
    assert ms.uyumluluk("", "1.0.1")["uyumlu"] is True


def test_uc_sirsiz_min_supported_ve_guncel():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    with TestClient(app) as c:
        d = c.get("/app/version").json()
    assert d["version"] == ms.guncel_surum() and "+" in d["version"]
    assert d["min_supported"] == ms.MIN_DESTEKLENEN
    assert d["live_allowed"] is False and d["verdict"] == "NO-GO"
    for yasak in ("password", "secret", "token", "api_key"):
        assert yasak not in str(d).lower()
