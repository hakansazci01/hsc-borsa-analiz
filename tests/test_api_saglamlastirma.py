"""API sağlamlaştırma: gövde sınırı, çift gönderim koruması, CORS, bilinmeyen alan."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import main as bm  # noqa: E402
from backend.app.main import MAX_GOVDE_BAYT, app  # noqa: E402
from backend.app.services import fcm_push  # noqa: E402


def _client() -> TestClient:
    return TestClient(app)


def test_buyuk_govde_413_ve_turkce_json():
    with _client() as c:
        r = c.post("/push/register", content=b"x" * (MAX_GOVDE_BAYT + 1),
                   headers={"Content-Type": "application/json"})
    assert r.status_code == 413
    d = r.json()
    assert d["reason"] == "govde_cok_buyuk" and d["ok"] is False
    assert "çok büyük" in d["mesaj"] and d["live_allowed"] is False


def test_normal_govde_gecer(monkeypatch):
    monkeypatch.setattr(fcm_push, "token_kaydet",
                        lambda *a, **kw: {"ok": True, "adet": 0})
    with _client() as c:
        r = c.post("/push/register", json={"token": "abc"})
    assert r.status_code == 200 and r.json()["ok"] is True


def test_bilinmeyen_alan_yok_sayilir(monkeypatch):
    yakalanan = {}

    def _kaydet(*a, **kw):
        yakalanan.update(kw)
        return {"ok": True}

    monkeypatch.setattr(fcm_push, "token_kaydet", _kaydet)
    with _client() as c:
        r = c.post("/push/register", json={"token": "abc", "bilinmeyen": 123})
    assert r.status_code == 200 and "bilinmeyen" not in yakalanan


def test_cok_buyuk_sayi_cokertmez(monkeypatch):
    monkeypatch.setattr(fcm_push, "token_kaydet", lambda *a, **kw: {"ok": True})
    with _client() as c:
        r = c.post("/push/register", json={"token": "abc", "n": 10 ** 400})
    assert r.status_code == 200


def test_push_send_cift_istek_tek_gonderim(monkeypatch):
    monkeypatch.setattr(bm, "_PUSH_SON", {})
    sayac = []
    monkeypatch.setattr(fcm_push, "gonder_hepsine",
                        lambda *a, **kw: sayac.append(1) or {"ok": True})
    with _client() as c:
        r1 = c.post("/push/send", json={"govde": "x"})
        r2 = c.post("/push/send", json={"govde": "x"})
    assert r1.status_code == 200 and len(sayac) == 1
    assert r2.json().get("tekrar") is True and r2.json().get("gonderilmedi") is True


def test_push_send_farkli_govde_iki_gonderim(monkeypatch):
    monkeypatch.setattr(bm, "_PUSH_SON", {})
    sayac = []
    monkeypatch.setattr(fcm_push, "gonder_hepsine",
                        lambda *a, **kw: sayac.append(1) or {"ok": True})
    with _client() as c:
        c.post("/push/send", json={"govde": "a"})
        c.post("/push/send", json={"govde": "b"})
    assert len(sayac) == 2


def test_cors_kotu_origin_yansitilmaz():
    with _client() as c:
        r = c.get("/health", headers={"Origin": "http://evil.example"})
    origin = r.headers.get("access-control-allow-origin")
    assert origin != "*"
    assert "evil.example" not in str(origin)
