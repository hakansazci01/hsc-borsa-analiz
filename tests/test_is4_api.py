"""İş 4 — uçtan uca API sözleşmesi: sağlık, giriş/çıkış, paper emir/iptal, 401/403."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import main as bmain  # noqa: E402
from backend.app.core import mobil_onay_api as ma  # noqa: E402
from ui import kill_switch, mobil_onay, order_gate  # noqa: E402


class _SahteAuth:
    async def login(self, username, password):
        return "tok-e2e" if (username, password) == ("e2e", "dogru-sifre-123") else None

    async def verify_token(self, token):
        return token == "tok-e2e"

    async def revoke_token(self, token):
        return token == "tok-e2e"


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(mobil_onay, "PROPOSALS", tmp_path / "mobil_onaylar.json")
    monkeypatch.setattr(mobil_onay, "AUDIT", tmp_path / "denetim.jsonl")
    monkeypatch.setattr(mobil_onay, "ENGINE_STATE", tmp_path / "engine.json")
    monkeypatch.setattr(mobil_onay, "BEKLEYEN_EMIRLER", tmp_path / "bekleyen.json")
    kf, hf = tmp_path / "KILL_SWITCH", tmp_path / "HALT_STATE"
    monkeypatch.setattr(kill_switch, "FILE", kf)
    monkeypatch.setattr(kill_switch, "HALT_FILE", hf)
    monkeypatch.setattr(kill_switch, "LOG", tmp_path / "kill.log")
    monkeypatch.setattr(kill_switch, "LEGACY_PATHS", ())
    monkeypatch.setattr(order_gate, "KILL_FILE", kf)
    monkeypatch.setattr(order_gate, "HALT_FILE", hf)
    monkeypatch.setattr(order_gate, "LEGACY_KILL_FILES", ())
    monkeypatch.setattr(bmain, "_mobile_auth_service", lambda: _SahteAuth())
    async def _tu(token):
        return {"tok-admin": "admin", "tok-viewer": "viewer"}.get(token)
    monkeypatch.setattr(ma, "_token_user", _tu)
    monkeypatch.setattr(ma, "_role_of", lambda u: "admin" if u == "admin" else "user")
    monkeypatch.setattr(ma, "flags", lambda: {
        "enabled": True, "order_approval": True, "kill_switch": True,
        "allowed_roles": ["admin"]})
    return tmp_path


def test_health_ve_korumali_uclar_401_403(ortam, monkeypatch):
    with TestClient(bmain.app) as c:
        h = c.get("/health")
        assert h.status_code == 200
        d = h.json()
        assert d["ok"] is True and d["paper_only"] is True and d["live_allowed"] is False
        assert "version" in d
        # Token yok / yanlış token -> 401; yetkisiz rol -> 403.
        assert c.get("/mobile/onaylar").status_code == 401
        assert c.get("/mobile/onaylar", headers={"X-HSC-Token": "yanlis"}).status_code == 401
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "tok-viewer"})
        assert r.status_code == 403 and r.json()["reason"] == "yetki_yok"
        # Uzaktan erişimde token yok -> 401; yerel ağda salt okunur uçlar 200.
        assert c.get("/digest", headers={"X-Forwarded-For": "1.2.3.4"}).status_code == 401
        assert c.get("/portfolio", headers={"X-Forwarded-For": "1.2.3.4"}).status_code == 401
        assert c.get("/digest", params={"limit": 2}).status_code == 200
        assert c.get("/portfolio").status_code == 200
        # Özellik bayrağı kapalı → token olsa da 403.
        monkeypatch.setattr(ma, "flags", lambda: {
            "enabled": False, "order_approval": False, "kill_switch": False,
            "allowed_roles": ["admin"]})
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "tok-admin"})
        assert r.status_code == 403 and r.json()["reason"] == "ozellik_kapali"


def test_giris_cikis_login_verify_logout(ortam):
    with TestClient(bmain.app) as c:
        r = c.post("/mobile_auth/login", json={"username": "e2e", "password": "dogru-sifre-123"})
        assert r.status_code == 200 and r.json()["token"] == "tok-e2e"
        r = c.post("/mobile_auth/login", json={"username": "e2e", "password": "yanlis"})
        assert r.status_code == 401
        r = c.post("/mobile_auth/verify", json={"token": "tok-e2e"})
        assert r.status_code == 200 and r.json()["valid"] is True
        r = c.post("/mobile_auth/logout", json={"token": "tok-e2e"})
        assert r.status_code == 200 and r.json()["ok"] is True
        # /auth/login uç noktası da aynı kimlik kaynağını kullanır.
        r = c.post("/auth/login", json={"username": "e2e", "password": "dogru-sifre-123"})
        assert r.status_code == 200 and r.json()["ok"] is True and r.json()["token"] == "tok-e2e"
        r = c.post("/auth/login", json={"username": "e2e", "password": "yanlis"})
        assert r.status_code == 200 and r.json()["ok"] is False


def test_paper_emir_onay_iptal_ve_pozisyon_ozet(ortam, monkeypatch):
    # Paper motoru gerçek kod, geçici durum dizini; onay gerçek paper dolumu üretir.
    from app.services import paper_engine as pe

    monkeypatch.setattr(pe, "STATE_DIR", ortam / "paper")
    monkeypatch.setattr(pe, "_kilit", lambda ad: __import__("contextlib").nullcontext())
    p1 = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.1, 100.0)
    p2 = mobil_onay.create_proposal("ETH_TRY", "BUY", 0.2, 50.0)
    with TestClient(bmain.app) as c:
        h = {"X-HSC-Token": "tok-admin"}
        # Paper emir verme: onayla → paper dolumu.
        r = c.post(f"/mobile/onaylar/{p1['id']}/onayla", headers=h)
        assert r.status_code == 200
        j = r.json()
        assert j["ok"] is True and j["paper"] is True and j["real_sent"] is False
        # Kağıt pozisyon listesi ve günlük özet gerçek durumdan gelir.
        assert len(pe.ozet("admin")["pozisyonlar"]) == 1
        r = c.get("/mobile/onaylar", headers=h)
        assert r.status_code == 200 and r.json()["ok"] is True
        # Emir iptal: reddet → durum reddedildi; ikinci işlem yok.
        r = c.post(f"/mobile/onaylar/{p2['id']}/reddet", headers=h)
        assert r.status_code == 200 and r.json()["status"] == "reddedildi"
        assert len(pe.ozet("admin")["pozisyonlar"]) == 1
        # Token yoksa 401, yetkisiz rol 403.
        assert c.post(f"/mobile/onaylar/{p2['id']}/onayla").status_code == 401
        r = c.post(f"/mobile/onaylar/{p2['id']}/onayla",
                   headers={"X-HSC-Token": "tok-viewer"})
        assert r.status_code == 403
