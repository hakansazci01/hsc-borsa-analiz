"""Meta + Gemini ::DEV90 — pratik, önizlemeye dayanıklı APK indirme akışı.

Not: Bu uçlar veritabanı/servis başlatma gerektirmez; lifespan açılmadan
TestClient kullanılır (arka plan beslemeleriyle kapanış yarışı olmaz).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from ui import install_bridge as ib

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def bridge(tmp_path, monkeypatch):
    monkeypatch.setattr(ib.auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(ib.setup_code, "lan_ip", lambda: "192.168.1.42")
    # APK dosyası yoksa endpoint 404/json döner — dummy APK ile 200 garantile.
    dummy = tmp_path / "dummy.apk"
    dummy.write_bytes(b"DUMMY_APK_CONTENT" * 100)  # >1000 byte
    monkeypatch.setattr(ib, "apk_path", lambda: dummy)
    return tmp_path


def _token():
    r = ib.issue("mobile", "+90 532 123 45 67", ttl_sec=600)
    assert r["ok"] is True
    return r["token"]


def test_dogrudan_apk_endpoint_suresiz_ve_tekrarlanabilir(bridge):
    # ::DEV — /apk token/TTL olmadan, defalarca indirilebilir.
    r1 = client.get("/apk")
    r2 = client.get("/apk")
    assert r1.status_code == 200 and r2.status_code == 200
    assert len(r1.content) == len(r2.content) > 1000
    assert "android.package-archive" in r1.headers.get("content-type", "")
    assert "attachment" in r1.headers.get("content-disposition", "")
    assert r1.headers.get("accept-ranges") == "bytes"


def test_get_page_does_not_consume_token(bridge):
    tok = _token()
    a = client.get(f"/install/download?t={tok}")
    b = client.get(f"/install/download?t={tok}")
    bad = client.get("/install/download?t=gecersiz")
    assert a.status_code == b.status_code == 200
    assert "APK'yı indir" in a.text and "method=\"post\"" in a.text
    assert "geçersiz" in bad.text.lower() or "süresi" in bad.text.lower()
    assert ib.verify(tok)["ok"] is True  # önizleme kodu YAKMADI


def test_post_redirect_and_range_download(bridge):
    tok = _token()
    r = client.post("/install/download", data={"t": tok}, follow_redirects=False)
    assert r.status_code == 303
    key = r.headers["location"].rsplit("/", 1)[-1]

    part = client.get(f"/install/file/{key}", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206
    assert part.headers["content-range"].startswith("bytes 0-99/")
    assert len(part.content) == 100

    full = client.get(f"/install/file/{key}")
    assert full.status_code == 200
    assert full.headers["content-disposition"].startswith("attachment")
    assert full.headers["accept-ranges"] == "bytes"
    assert len(full.content) == len(part.content) + 0 or len(full.content) > 99

    again = client.post("/install/download", data={"t": tok})
    assert again.status_code == 200 and again.json()["ok"] is False


def test_expired_file_key_fails_closed(bridge):
    tok = _token()
    s = ib.open_file_session(tok)
    key = s["key"]
    rows = ib._read_file_sessions()
    rows[key]["expires"] = 1
    ib._write_file_sessions(rows)
    r = client.get(f"/install/file/{key}")
    assert r.status_code == 200 and r.json()["ok"] is False
    assert r.json()["verdict"] == "NO-GO"

    assert ib._read_file_sessions()[key]["expires"] == 1
