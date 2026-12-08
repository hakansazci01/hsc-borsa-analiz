"""Meta ::DEV47 — güvenli kurulum köprüsü. SMS API anahtarı YOK, tek kullanımlık."""
from __future__ import annotations

from ui import install_bridge as ib


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(ib.auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(ib.setup_code, "lan_ip", lambda: "192.168.1.42")
    # APK dosyası canlı ortamda yok — manifest başarısız olmasın diye dummy.
    dummy = tmp_path / "dummy.apk"
    dummy.write_bytes(b"DUMMY_APK_CONTENT" * 100)  # >1000 byte
    monkeypatch.setattr(ib, "apk_path", lambda: dummy)
    return tmp_path / ib.TOKEN_FILE


def test_manifest(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    m = ib.manifest()
    assert m["ok"] is True and len(m["sha256"]) == 64
    assert m["size"] > 0 and m["content_type"].endswith("package-archive")
    assert m["live_allowed"] is False


def test_dogrudan_suresiz_baglanti(tmp_path, monkeypatch):
    # ::DEV — kullanıcı "bağlantı sınırsız olsun" istedi: token/TTL/tüketim yok.
    _setup(tmp_path, monkeypatch)
    assert ib.direct_url() == "http://192.168.1.42:8010/apk"
    r = ib.permanent_link()
    assert r["ok"] is True and r["expires_in"] is None and r["one_time"] is False
    assert r["url"].endswith("/apk") and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["size"] > 0
    # İki çağrı aynı bağlantıyı verir — tüketim yok.
    assert ib.permanent_link()["url"] == r["url"]


def test_issue_verify_consume_single_use(tmp_path, monkeypatch):
    ledger = _setup(tmp_path, monkeypatch)
    r = ib.issue("mobile", "+90 532 123 45 67", ttl_sec=600)
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["auto_run"] is False
    assert r["requires_user_consent"] is True
    assert "192.168.1.42:8010/install/download?t=" in r["url"]
    assert r["sms_uri"].startswith("sms:+905321234567?body=")
    assert len(r["steps"]) >= 4 and "Bilinmeyen kaynak" in " ".join(r["steps"])
    assert ledger.exists() and len(ledger.read_text(encoding="utf-8").splitlines()) == 1

    token = r["token"]
    assert ib.verify(token)["ok"] is True
    c = ib.consume(token)
    assert c["ok"] is True and c["verdict"] == "NO-GO"
    assert ib.consume(token)["ok"] is False  # tek kullanımlık
    assert ib.verify(token)["ok"] is False

    s = ib.snapshot(5)
    assert s["ok"] is True and s["auto_run"] is False
    assert s["requires_user_consent"] is True and s["issued"] == 1
    assert s["recent"][0]["phone"] == "+90...67" or s["recent"][0]["phone"].endswith("67")


def test_sms_body_reflects_real_ttl(tmp_path, monkeypatch):
    """::DEV87 — SMS metnindeki süre gerçek TTL ile aynı olmalı."""
    from urllib.parse import parse_qs, unquote, urlparse

    _setup(tmp_path, monkeypatch)
    r = ib.issue("mobile", "+905321234567", ttl_sec=1800)
    body = unquote(parse_qs(urlparse(r["sms_uri"]).query)["body"][0])
    assert body.startswith("HSC kurulum bağlantısı (30 dk): ")
    assert r["expires_in"] == 1800


def test_invalid_inputs_and_tamper_fail_closed(tmp_path, monkeypatch):
    ledger = _setup(tmp_path, monkeypatch)
    for target, phone, ttl in (("pc", "+905321234567", 600),
                               ("mobile", "abc", 600),
                               ("mobile", "+905321234567", 5),
                               ("mobile", "+905321234567", 999999)):
        r = ib.issue(target, phone, ttl)
        assert r["ok"] is False and r["live_allowed"] is False
    assert not ledger.exists()

    r = ib.issue("mobile", "+905321234567")
    assert r["ok"] is True
    token = r["token"]
    bad = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert ib.verify(bad)["ok"] is False
    assert ib.verify("rastgele")["ok"] is False
    assert ib.consume(bad)["ok"] is False


def test_status_tracking(tmp_path, monkeypatch):
    """Meta ::DEV49 — token durumları tek ekranda, GO kilidi sabit."""
    _setup(tmp_path, monkeypatch)
    first = ib.issue("mobile", "+905321234567")
    s = ib.status(5)
    assert s["ok"] is True and s["go"] is False and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["auto_run"] is False
    assert s["counts"]["geçerli"] == 1 and s["total"] == 1
    assert s["items"][0]["state"] == "geçerli"

    ib.consume(first["token"])
    s2 = ib.status(5)
    assert s2["counts"]["kullanıldı"] == 1
    assert s2["counts"]["geçerli"] == 0
    assert s2["items"][0]["state"] == "kullanıldı"

    ib._append_token({"id": "surebitik", "at": "2026-11-25T00:00:00",
                      "target": "mobile", "phone": "+90...67", "expires": 1,
                      "used": False, "live_allowed": False})
    s3 = ib.status(5)
    assert s3["counts"]["süresi doldu"] == 1
    assert any(i["state"] == "süresi doldu" for i in s3["items"])


def test_endpoints(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    _setup(tmp_path, monkeypatch)
    with TestClient(app) as c:
        b = c.get("/install/bridge")
        st = c.get("/install/status?limit=3")
        m = c.get("/install/manifest")
        link = c.post("/install/link", json={"target": "mobile",
                                             "phone": "+905321234567",
                                             "ttl_sec": 600, "port": 8010})
        tok = link.json().get("token", "")
        v = c.get(f"/install/verify?t={tok}")
        page = c.get(f"/install/download?t={tok}")
        # ::DEV90 — GET sadece form sayfası; kodu TÜKETMEZ.
        dl = c.post("/install/download", data={"t": tok}, follow_redirects=True)
        dl2 = c.post("/install/download", data={"t": tok})
        cmd_ok = c.post("/device/command", json={"action": "status_request",
                                                 "target": "mobil"})
        cmd_bad = c.post("/device/command", json={"action": "place_order",
                                                  "target": "mobil"})
    assert b.status_code == 200 and b.json()["verdict"] == "NO-GO"
    assert st.status_code == 200 and st.json()["verdict"] == "NO-GO"
    assert st.json()["go"] is False and "counts" in st.json()
    assert m.status_code == 200 and m.json()["ok"] is True
    assert link.status_code == 200 and link.json()["ok"] is True
    assert v.status_code == 200 and v.json()["ok"] is True
    assert page.status_code == 200 and "APK'yı indir" in page.text
    assert dl.status_code == 200 and dl.headers["content-type"].endswith("package-archive")
    assert dl.headers.get("accept-ranges") == "bytes"
    assert len(dl.content) > 1000
    assert dl2.status_code == 200 and dl2.json()["ok"] is False  # tek kullanım
    assert cmd_ok.json()["ok"] is True and cmd_ok.json()["verdict"] == "NO-GO"
    assert cmd_bad.json()["ok"] is False and cmd_bad.json()["live_allowed"] is False
