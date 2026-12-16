"""P0-66 — mobil emir onayı + acil durdurma: yetki, kapı, KILL_SWITCH, denetim."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core import mobil_onay_api as ma  # noqa: E402

_GERCEK_FLAGS = ma.flags
from backend.app.main import app  # noqa: E402
from ui import kill_switch, mobil_onay, order_gate, tr_scalper  # noqa: E402


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(mobil_onay, "PROPOSALS", tmp_path / "mobil_onaylar.json")
    monkeypatch.setattr(mobil_onay, "AUDIT", tmp_path / "mobil_onay_denetim.jsonl")
    monkeypatch.setattr(mobil_onay, "ENGINE_STATE", tmp_path / "engine_state.json")
    monkeypatch.setattr(mobil_onay, "BEKLEYEN_EMIRLER", tmp_path / "bekleyen.json")
    monkeypatch.setattr(kill_switch, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(kill_switch, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(kill_switch, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(kill_switch, "LEGACY_PATHS", ())
    monkeypatch.setattr(order_gate, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(order_gate, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(order_gate, "LEGACY_KILL_FILES", ())
    # Test kullanıcıları: tok-admin (admin), tok-viewer (user)
    async def _tu(token):
        return {"tok-admin": "admin", "tok-viewer": "viewer"}.get(token)
    monkeypatch.setattr(ma, "_token_user", _tu)
    monkeypatch.setattr(ma, "_role_of", lambda u: "admin" if u == "admin" else "user")
    monkeypatch.setattr(ma, "flags", lambda: {
        "enabled": True, "order_approval": True, "kill_switch": True,
        "allowed_roles": ["admin"]})
    return tmp_path


def _client():
    return TestClient(app)


def test_1_yetkisiz_istek_401_403(ortam):
    with _client() as c:
        assert c.get("/mobile/onaylar").status_code == 401
        assert c.post("/mobile/actions/kill-switch").status_code == 401
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "yanlis"})
        assert r.status_code == 401
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "tok-viewer"})
        assert r.status_code == 403 and r.json()["reason"] == "yetki_yok"
        r = c.post("/mobile/actions/kill-switch",
                   headers={"X-HSC-Token": "tok-admin",
                            "Origin": "http://evil.example"})
        assert r.status_code == 403 and r.json()["reason"] == "csrf_reddi"
        r = c.post("/mobile/onaylar/yok/onayla",
                   headers={"X-HSC-Token": "tok-viewer"})
        assert r.status_code == 403


def test_2_onay_emir_kapisindan_gecer_gercek_emir_gitmez(ortam, monkeypatch):
    p = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.001, 100000.0, "test")
    assert order_gate.allow_real_orders() is False  # config allow_real_orders: false
    gercek = []
    monkeypatch.setattr(tr_scalper, "_order",
                        lambda *a, **kw: gercek.append((a, kw)) or {"ok": True})
    kagit = []
    monkeypatch.setattr(mobil_onay, "_paper_calistir",
                        lambda user, **kw: kagit.append((user, kw)) or
                        {"ok": True, "reason_code": "doldu"})
    with _client() as c:
        r = c.post(f"/mobile/onaylar/{p['id']}/onayla",
                   headers={"X-HSC-Token": "tok-admin"})
        assert r.status_code == 200
        b = r.json()
        assert b["ok"] is True and b["paper"] is True
        assert b["real_sent"] is False and b["gate_allowed"] is False
        assert b["gate_reason"]  # emir kapısı nedeniyle engellendi
        assert len(kagit) == 1 and gercek == []
        assert b["proposal"]["status"] == "onaylandi"
        # reddet yolu
        p2 = mobil_onay.create_proposal("ETH_TRY", "BUY", 0.01, 1000.0)
        r2 = c.post(f"/mobile/onaylar/{p2['id']}/reddet",
                    headers={"X-HSC-Token": "tok-admin"})
        assert r2.status_code == 200 and r2.json()["ok"] is True
        assert r2.json()["status"] == "reddedildi"


def test_3_durdurma_kill_switch_olusturur_ve_sonuc_doner(ortam, monkeypatch):
    (ortam / "engine_state.json").write_text(json.dumps(
        {"active": {"BTC_TRY:CRASH_BID": {"order_id": 111}}}), encoding="utf-8")
    (ortam / "bekleyen.json").write_text(json.dumps(
        {"ETH_TRY": {"order_id": 222}}), encoding="utf-8")

    def _iptal(oid):
        if oid == 111:
            return {"ok": True, "status": "CANCELLED"}
        return {"ok": False, "reason": "borsa_baglantisi_yok"}
    monkeypatch.setattr(tr_scalper, "cancel_order", _iptal)
    assert kill_switch.FILE.exists() is False
    with _client() as c:
        r = c.post("/mobile/actions/kill-switch",
                   headers={"X-HSC-Token": "tok-admin"})
        assert r.status_code == 200
        b = r.json()
        assert b["ok"] is True and b["kill_switch"] is True
        assert kill_switch.FILE.exists() is True
        assert [x["order_id"] for x in b["emirler"]["iptal_edilen"]] == [111]
        assert [x["order_id"] for x in b["emirler"]["iptal_edilemeyen"]] == [222]
        assert len(b["surecler"]) >= 1
        assert all(s["durum"] == "kill_switch_sinyali_yazildi" for s in b["surecler"])


def test_4_denetim_kaydi_yazilir(ortam, monkeypatch):
    monkeypatch.setattr(mobil_onay, "_paper_calistir",
                        lambda user, **kw: {"ok": True, "reason_code": "doldu"})
    p1 = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.001, 100000.0)
    p2 = mobil_onay.create_proposal("ETH_TRY", "BUY", 0.01, 1000.0)
    with _client() as c:
        c.post(f"/mobile/onaylar/{p1['id']}/onayla",
               headers={"X-HSC-Token": "tok-admin"})
        c.post(f"/mobile/onaylar/{p2['id']}/reddet",
               headers={"X-HSC-Token": "tok-admin"})
        c.post("/mobile/actions/kill-switch",
               headers={"X-HSC-Token": "tok-admin"})
    satirlar = [json.loads(x) for x in mobil_onay.AUDIT.read_text(
        encoding="utf-8").splitlines() if x.strip()]
    assert len(satirlar) >= 3
    eylemler = {r["action"] for r in satirlar}
    assert {"onayla", "reddet", "kill_switch"} <= eylemler
    for r in satirlar:
        assert r["user"] == "admin"
        assert r["ts"] > 0 and "T" in r["at"]
        assert r["result"] in ("ok", "red", "hata")


def test_5_ozellik_kapaliyken_403(ortam, monkeypatch):
    # Gerçek config: varsayılan kapalı
    gercek = _GERCEK_FLAGS(ma.CONFIG_PATH)
    assert gercek["enabled"] is False
    assert gercek["order_approval"] is False and gercek["kill_switch"] is False
    monkeypatch.setattr(ma, "flags", lambda: _GERCEK_FLAGS(ma.CONFIG_PATH))
    with _client() as c:
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "tok-admin"})
        assert r.status_code == 403 and r.json()["reason"] == "ozellik_kapali"
        r = c.post("/mobile/actions/kill-switch",
                   headers={"X-HSC-Token": "tok-admin"})
        assert r.status_code == 403 and r.json()["reason"] == "ozellik_kapali"
        assert not kill_switch.FILE.exists()
    # Bozuk/eksik config → kapalı
    bozuk = ortam / "bozuk.yaml"
    bozuk.write_text("mobile_actions: [bozuk" + chr(10), encoding="utf-8")
    assert _GERCEK_FLAGS(bozuk)["enabled"] is False
    yok = _GERCEK_FLAGS(ortam / "olmayan.yaml")
    assert yok["enabled"] is False and yok["allowed_roles"] == ["admin"]
    # enabled=true ama özellik kapalı → 403
    monkeypatch.setattr(ma, "flags", lambda: {
        "enabled": True, "order_approval": False, "kill_switch": False,
        "allowed_roles": ["admin"]})
    with _client() as c:
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "tok-admin"})
        assert r.status_code == 403 and r.json()["reason"] == "ozellik_kapali"


def test_6_ayni_oneri_iki_kez_onaylanamaz(ortam, monkeypatch):
    kagit = []
    monkeypatch.setattr(
        mobil_onay, "_paper_calistir",
        lambda user, **kw: kagit.append(kw) or {"ok": True, "reason_code": "doldu"})
    p = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.001, 100000.0)
    with _client() as c:
        h = {"X-HSC-Token": "tok-admin"}
        r1 = c.post(f"/mobile/onaylar/{p['id']}/onayla", headers=h)
        r2 = c.post(f"/mobile/onaylar/{p['id']}/onayla", headers=h)
    assert r1.json()["ok"] is True
    assert r2.status_code == 200 and r2.json()["ok"] is False
    assert r2.json()["reason"] == "sonuclanmis"
    assert len(kagit) == 1  # ikinci onay ikinci kağıt/gerçek emir üretmedi


def test_7_kill_switch_aktifken_onay_reddedilir(ortam, monkeypatch):
    kagit = []
    monkeypatch.setattr(
        mobil_onay, "_paper_calistir",
        lambda *a, **kw: kagit.append(1) or {"ok": True})
    kill_switch.FILE.write_text("test kill", encoding="utf-8")
    p = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.001, 100000.0)
    with _client() as c:
        r = c.post(f"/mobile/onaylar/{p['id']}/onayla",
                   headers={"X-HSC-Token": "tok-admin"})
    assert r.status_code == 200
    assert r.json()["ok"] is False and r.json()["kill_switch"] is True
    assert kagit == []


def test_8_gecersiz_oneri_reddedilir(ortam):
    for kw in ({"qty": 0}, {"qty": -1}, {"price": 0}, {"side": "X"}):
        args = {"symbol": "BTC_TRY", "side": "BUY", "qty": 1.0,
                "price": 10.0, **kw}
        with pytest.raises(ValueError):
            mobil_onay.create_proposal(**args)
    assert mobil_onay.list_proposals() == []


def test_9_onay_yolunda_kapi_tek_kez_cagrilir(ortam, monkeypatch):
    """P0-66 açığı: dış guard + _order içindeki guard token'ı iki kez tüketmesin."""
    p = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.001, 100000.0)
    sayac = []
    monkeypatch.setattr(order_gate, "guard",
                        lambda *a, **kw: sayac.append(1) or (True, "test_kapisi"))
    cagri = {}

    def _fake_order(*a, **kw):
        cagri.update(kw)
        return {"ok": True}

    monkeypatch.setattr(tr_scalper, "_order", _fake_order)
    with _client() as c:
        r = c.post(f"/mobile/onaylar/{p['id']}/onayla",
                   headers={"X-HSC-Token": "tok-admin"})
    assert r.status_code == 200 and r.json()["real_sent"] is True
    assert len(sayac) == 1                 # kapı yalnız BİR kez
    assert cagri.get("gate_checked") is True


def test_11_liste_kapi_ve_kill_durumu_doner(ortam):
    with _client() as c:
        r = c.get("/mobile/onaylar", headers={"X-HSC-Token": "tok-admin"})
    assert r.status_code == 200
    b = r.json()
    assert b["gate"]["paper_only"] is True
    assert b["gate"]["live_allowed"] is False
    assert b["kill_switch"] is False
    assert isinstance(b["limit_takip"], list)
    assert b["verdict"] == "NO-GO" and b["live_allowed"] is False


def test_10_gate_checked_ikinci_kapiyi_atlar(monkeypatch):
    from ui import order_guard

    def _patla(*a, **kw):
        raise AssertionError("order_gate.guard ikinci kez çağrıldı")

    monkeypatch.setattr(order_gate, "guard", _patla)
    monkeypatch.setattr(order_guard, "allow_order", lambda: (False, "test_kapisi"))
    r = tr_scalper._order("BTC_TRY", 0, 1.0, gate_checked=True)
    assert r == {"ok": False, "reason": "test_kapisi"}
