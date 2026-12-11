"""Uzak (tünel/internet) erişimde TÜM uçlar kimlik ister mi?

HTTP ara katmanı yalnız X-Forwarded-For / CF-Connecting-IP varsa devreye
girer. Bu test her GET rotasını o başlıkla dener: izin listesi dışındakiler
401 dönmeli. Yeni bir uç eklenip kimliksiz bırakılırsa test kırılır.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app

IZINLI = {"/health", "/auth/login", "/auth/verify", "/apk", "/docs",
          "/openapi.json", "/redoc", "/docs/oauth2-redirect"}


def test_uzak_erisim_tum_get_uclarinda_kimlik_ister():
    with TestClient(app) as c:
        eksik: list[tuple[str, int]] = []
        for r in app.routes:
            path = getattr(r, "path", "")
            if "GET" not in (getattr(r, "methods", None) or set()):
                continue
            if path in IZINLI:
                continue
            y = c.get(path, params={"symbol": "BTC_TRY", "limit": 5},
                      headers={"X-Forwarded-For": "1.2.3.4"})
            if y.status_code != 401:
                eksik.append((path, y.status_code))
        assert eksik == [], f"kimliksiz erisilebilen uzak uclar: {eksik}"


def test_uzak_erisim_health_acik():
    with TestClient(app) as c:
        r = c.get("/health", headers={"X-Forwarded-For": "1.2.3.4"})
        assert r.status_code == 200
        assert r.json().get("paper_only") is True
