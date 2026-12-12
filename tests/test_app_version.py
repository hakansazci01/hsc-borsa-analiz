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


def test_uzak_erisim_token_ister_yerel_serbest():
    """Yerel ağ serbest; internetten (X-Forwarded-For) gelen token ister."""
    with TestClient(app) as c:
        assert c.get("/portfolio").status_code == 200  # yerel ağ
        r = c.get("/portfolio", headers={"X-Forwarded-For": "1.2.3.4"})
        assert r.status_code == 401
        assert r.json()["verdict"] == "NO-GO"
        assert r.json()["live_allowed"] is False
        # sağlık ve giriş uzaktan da açık olmalı
        assert c.get("/health",
                     headers={"X-Forwarded-For": "1.2.3.4"}).status_code == 200
        giris = c.post("/auth/login", json={"username": "", "password": ""},
                       headers={"X-Forwarded-For": "1.2.3.4"})
        assert giris.status_code < 500


def test_guvenlik_basliklari():
    with TestClient(app) as c:
        h = c.get("/health").headers
        assert h.get("x-content-type-options") == "nosniff"
        assert h.get("x-frame-options") == "SAMEORIGIN"
        assert h.get("referrer-policy") == "no-referrer"
        assert h.get("cache-control") == "no-store"


def test_ws_uzak_erisim_token_ister_yerel_serbest():
    """WS: yerel ağ bağlanır; tünelden (X-Forwarded-For) token yoksa reddedilir."""
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with TestClient(app) as c:
        with c.websocket_connect("/ws") as ws:
            ws.send_text("merhaba")
            assert ws.receive_json()["type"] == "echo"
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(
                    "/ws", headers={"X-Forwarded-For": "1.2.3.4"}) as ws:
                ws.receive_text()


def test_orders_open_mutabakat_ve_sorgu(monkeypatch):
    """Acik emir okuma ucu gercek veriyi mutabakata verir; emir gondermez."""
    from ui import binance_tr_bot as b

    monkeypatch.setattr(
        b, "_request",
        lambda path, **kw: (True, {"data": {"list": [
            {"orderId": 11, "clientOrderId": "CID-1", "status": "NEW",
             "executedQty": "0.0"}]}}))
    with TestClient(app) as c:
        r = c.get("/orders/open")
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True and d["count"] == 1
        assert d["live_allowed"] is False and d["verdict"] == "NO-GO"
        assert isinstance(d["mutabakat"], dict)
        q = c.get("/orders/query/11")
        assert q.status_code == 200
        assert q.json()["live_allowed"] is False


def test_orders_open_borsa_hatasinda_cokmez(monkeypatch):
    from ui import binance_tr_bot as b

    def patla(path, **kw):
        raise RuntimeError("ag yok")

    monkeypatch.setattr(b, "_request", patla)
    with TestClient(app) as c:
        r = c.get("/orders/open")
    assert r.status_code == 200
    assert r.json()["ok"] is False
    assert r.json()["live_allowed"] is False
