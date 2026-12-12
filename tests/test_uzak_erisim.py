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


# ---------------------------------------------------------------
# Vekil başlığı YOKKEN doğrudan bağlantı: istemci IP'si genel ise uzak
# sayılmalı. Yönlendirici portu dışarı açtığında istek "yerel" sanılmasın.
# ---------------------------------------------------------------

def _istemci(ip: str):
    return TestClient(app, client=(ip, 54321))


def test_ozel_ip_istemci_yerel_sayilir():
    with _istemci("192.168.1.50") as c:
        assert c.get("/portfolio").status_code == 200


def test_dogrudan_genel_ip_kimlik_ister():
    with _istemci("8.8.4.4") as c:
        r = c.get("/portfolio")
        assert r.status_code == 401
        assert r.json()["verdict"] == "NO-GO"
        assert r.json()["live_allowed"] is False


def test_dogrudan_genel_ip_saglik_acik():
    with _istemci("8.8.4.4") as c:
        assert c.get("/health").status_code == 200


def test_dogrudan_genel_ip_ws_reddeder():
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with _istemci("8.8.4.4") as c:
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws") as ws:
                ws.receive_text()


def test_istemci_uzak_mi_kenar_durumlar():
    from backend.app.main import _istemci_uzak_mi

    assert _istemci_uzak_mi("8.8.8.8") is True
    assert _istemci_uzak_mi("1.1.1.1") is True
    assert _istemci_uzak_mi("2001:4860:4860::8888") is True
    assert _istemci_uzak_mi("127.0.0.1") is False
    assert _istemci_uzak_mi("10.1.2.3") is False
    assert _istemci_uzak_mi("172.16.0.9") is False
    assert _istemci_uzak_mi("192.168.1.122") is False
    assert _istemci_uzak_mi("::1") is False
    assert _istemci_uzak_mi("169.254.1.1") is False
    # Python, TEST-NET-3 bloğunu (203.0.113.0/24) "özel" sayar; bu yüzden
    # testlerde 203.0.113.x kullanılmaz (8.8.4.4 gerçek genel IP'dir).
    assert _istemci_uzak_mi("203.0.113.9") is False
    assert _istemci_uzak_mi("testclient") is False
    assert _istemci_uzak_mi("") is False
