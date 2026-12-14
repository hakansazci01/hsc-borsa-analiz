"""Sinyal marketi testleri (ağ yok, emir yok, sandbox users/)."""
from __future__ import annotations

from ui import auth, sinyal_market as sm


def _sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    return tmp_path


def test_yayinla_ve_listele(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    r = sm.yayinla("lider", [
        {"symbol": "btc_try", "side": "al", "price": 100},
        {"symbol": "ETH_TRY", "side": "SAT", "price": "200.5"},
        {"symbol": "", "side": "AL", "price": 1},          # geçersiz
        {"symbol": "X", "side": "BELKI", "price": 1},      # geçersiz
        {"symbol": "Y", "side": "AL", "price": 0},         # geçersiz
    ], baslik="gunluk")
    assert r["ok"] is True and r["sinyal_sayisi"] == 2
    assert r["live_allowed"] is False and r["verdict"] == "NO-GO"
    l = sm.liste()
    assert l["saglayici_sayisi"] == 1 and l["toplam_sinyal"] == 2
    s = l["saglayicilar"][0]
    assert s["saglayici"] == "lider" and s["yayin"] == 1
    assert s["son_sinyaller"][0]["symbol"] == "BTC_TRY"


def test_yayin_hatalari(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    assert sm.yayinla("", [{"symbol": "A", "side": "AL", "price": 1}])["ok"] is False
    assert sm.yayinla("x", [])["ok"] is False
    assert sm.yayinla("x", [{"symbol": "A", "side": "AL", "price": "yok"}])["ok"] is False


def test_abonelik_ekle_birak(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    r = sm.abone_ol("takipci", "lider")
    assert r["ok"] is True and r["abonelikler"] == ["lider"]
    assert sm.abonelikler("takipci")["abonelikler"] == ["lider"]
    # kendine abone olunamaz
    assert sm.abone_ol("lider", "lider")["ok"] is False
    sm.abone_ol("takipci", "lider", takip=False)
    assert sm.abonelikler("takipci")["abonelikler"] == []


def test_takip_et_kagit_copy_trading(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    sm.yayinla("lider", [
        {"symbol": "BTC_TRY", "side": "AL", "price": 100},
        {"symbol": "BTC_TRY", "side": "SAT", "price": 110},
    ])
    sm.abone_ol("takipci", "lider")
    r = sm.takip_et("takipci", 1000.0, kopya_orani=0.1)
    assert r["ok"] is True and r["kapanan_sayisi"] == 1
    assert r["net_try"] > 0
    assert r["abonelikler"] == ["lider"]
    assert r["live_allowed"] is False and r["verdict"] == "NO-GO"
    # abonelik yoksa fail-closed
    assert sm.takip_et("yabanci", 1000.0)["ok"] is False


def test_analiz():
    a = sm.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False


def test_uc_noktalari(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    _sandbox(tmp_path, monkeypatch)
    from backend.app.main import app

    with TestClient(app) as c:
        y = c.post("/signal/publish", json={
            "saglayici": "lider",
            "sinyaller": [{"symbol": "BTC_TRY", "side": "AL", "price": 100},
                          {"symbol": "BTC_TRY", "side": "SAT", "price": 110}]})
        assert y.status_code == 200 and y.json()["ok"] is True
        assert c.get("/signal/market").json()["saglayici_sayisi"] == 1
        assert c.post("/signal/subscribe", json={
            "kullanici": "takipci", "saglayici": "lider"}).json()["ok"] is True
        t = c.post("/signal/follow", json={"kullanici": "takipci", "sermaye": 1000})
        assert t.status_code == 200 and t.json()["ok"] is True
        assert t.json()["live_allowed"] is False
        assert c.post("/signal/follow", json={"kullanici": "yok", "sermaye": 1000}).json()["ok"] is False
