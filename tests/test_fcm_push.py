"""FCM push gonderici testleri (ag YOK: opener enjekte edilir)."""
from __future__ import annotations

import base64
import json

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.app.services import fcm_push as fcm


def _hesap(tmp_path, monkeypatch):
    anahtar = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = anahtar.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()).decode()
    yol = tmp_path / "fcm.json"
    yol.write_text(json.dumps({"client_email": "x@y.iam.gserviceaccount.com",
                              "private_key": pem,
                              "project_id": "hsc-test"}), encoding="utf-8")
    monkeypatch.setattr(fcm, "HESAP_DOSYA", yol)
    return yol


class _Yanit:
    def __init__(self, data):
        self._b = json.dumps(data).encode()

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_hesap_yoksa_fail_soft(tmp_path, monkeypatch):
    monkeypatch.setattr(fcm, "HESAP_DOSYA", tmp_path / "yok.json")
    assert fcm.hesap() is None
    assert fcm.hazir() is False
    assert fcm.erisim_tokeni()["reason"] == "hesap_yok"
    assert fcm.gonder("cihaz", "t", "b")["ok"] is False


def test_jwt_yapisi(tmp_path, monkeypatch):
    _hesap(tmp_path, monkeypatch)
    h = fcm.hesap()
    assert h is not None
    parcalar = fcm._jwt(h).split(".")
    assert len(parcalar) == 3
    def coz(x):
        return json.loads(base64.urlsafe_b64decode(x + "=" * (-len(x) % 4)))
    assert coz(parcalar[0])["alg"] == "RS256"
    govde = coz(parcalar[1])
    assert govde["iss"] == h["client_email"]
    assert govde["scope"] == fcm.KAPSAM
    assert govde["exp"] > govde["iat"]


def test_token_ve_gonderim(tmp_path, monkeypatch):
    _hesap(tmp_path, monkeypatch)
    gorulen = {}

    def opener(req, timeout=None):
        gorulen["url"] = req.full_url
        if req.full_url == fcm.TOKEN_URL:
            assert b"jwt-bearer" in req.data
            return _Yanit({"access_token": "erisim-tok", "expires_in": 3600})
        gorulen["auth"] = req.get_header("Authorization")
        gorulen["govde"] = json.loads(req.data.decode())
        return _Yanit({"name": "projects/hsc-test/messages/123"})

    t = fcm.erisim_tokeni(opener=opener)
    assert t["ok"] is True and t["token"] == "erisim-tok"

    r = fcm.gonder("cihaz-tok", "Baslik", "Govde", {"tip": "test"}, opener=opener)
    assert r["ok"] is True and r["id"].endswith("123")
    assert r["live_allowed"] is False
    assert "projects/hsc-test/messages:send" in gorulen["url"]
    assert gorulen["auth"] == "Bearer erisim-tok"
    assert gorulen["govde"]["message"]["token"] == "cihaz-tok"
    assert gorulen["govde"]["message"]["data"] == {"tip": "test"}


def test_bos_cihaz_tokeni():
    r = fcm.gonder("", "t", "b")
    assert r["ok"] is False and r["reason"] == "cihaz_token_yok"


def test_analiz():
    a = fcm.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False

def test_token_deposu_ve_gonder_hepsine(tmp_path, monkeypatch):
    monkeypatch.setattr(fcm, "TOKEN_DOSYA", tmp_path / "tok.json")
    monkeypatch.setattr(fcm, "HESAP_DOSYA", tmp_path / "yok.json")
    assert fcm.tokenler() == {}
    assert fcm.token_kaydet("")["ok"] is False
    assert fcm.token_kaydet("t1", cihaz="telefon")["adet"] == 1
    assert fcm.token_kaydet("t2", kullanici="ali")["adet"] == 2
    assert set(fcm.tokenler()) == {"t1", "t2"}
    # hesap yok -> gonderim fail-soft
    r = fcm.gonder_hepsine("b", "g")
    assert r["denenen"] == 2 and r["gonderildi"] == 0 and r["ok"] is False


def test_gonder_hepsine_basarili(tmp_path, monkeypatch):
    _hesap(tmp_path, monkeypatch)
    monkeypatch.setattr(fcm, "TOKEN_DOSYA", tmp_path / "tok.json")
    fcm.token_kaydet("a")
    fcm.token_kaydet("b")

    def opener(req, timeout=None):
        if req.full_url == fcm.TOKEN_URL:
            return _Yanit({"access_token": "tok", "expires_in": 3600})
        return _Yanit({"name": "projects/hsc-test/messages/1"})

    r = fcm.gonder_hepsine("B", "G", opener=opener)
    assert r["ok"] is True and r["gonderildi"] == 2 and r["denenen"] == 2


def test_push_uc_noktalari(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setattr(fcm, "TOKEN_DOSYA", tmp_path / "tok.json")
    from backend.app.main import app

    with TestClient(app) as c:
        s = c.get("/push/status").json()
        assert s["ok"] is True and s["cihaz"] == 0
        r = c.post("/push/register", json={"token": "abc", "cihaz": "test"})
        assert r.json()["ok"] is True and r.json()["adet"] == 1
        monkeypatch.setattr(fcm, "gonder_hepsine",
                            lambda *a, **k: {"ok": True, "gonderildi": 1})
        g = c.post("/push/send", json={"baslik": "t", "govde": "g"})
        assert g.json()["ok"] is True
