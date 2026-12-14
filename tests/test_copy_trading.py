"""Copy trading (kâğıt) testleri (ağ yok, emir yok)."""
from __future__ import annotations

from ui import copy_trading as ct


def test_al_sat_dongusu_komisyonlu():
    sinyaller = [
        {"symbol": "BTC_TRY", "side": "AL", "price": 100.0},
        {"symbol": "BTC_TRY", "side": "SAT", "price": 110.0},
    ]
    r = ct.kopyala(sinyaller, 1000.0, kopya_orani=0.1, komisyon_pct=0.001)
    assert r["ok"] is True and r["islem"] == 2
    assert r["kapanan_sayisi"] == 1
    k = r["kapanan"][0]
    # 100 TL alım, %10 kâr, iki yön komisyon -> net yaklaşık +9,79 TL
    assert 9.5 < k["net_try"] < 10.0
    assert r["komisyon_try"] > 0
    assert r["net_try"] == round(k["net_try"], 4)  # açık pozisyon yok
    assert r["live_allowed"] is False and r["verdict"] == "NO-GO"


def test_max_pozisyon_ve_tekrar_alim_engeli():
    sinyaller = [
        {"symbol": "A", "side": "AL", "price": 10},
        {"symbol": "A", "side": "AL", "price": 11},   # aynı sembol: atlanır
        {"symbol": "B", "side": "AL", "price": 10},
        {"symbol": "C", "side": "AL", "price": 10},   # tavan 2: atlanır
    ]
    r = ct.kopyala(sinyaller, 1000.0, kopya_orani=0.1, max_pozisyon=2)
    assert r["islem"] == 2 and r["atlanan"] == 2
    assert set(r["acik_pozisyon"]) == {"A", "B"}


def test_sat_pozisyon_yoksa_atlanir_ve_acik_deger():
    sinyaller = [
        {"symbol": "X", "side": "SAT", "price": 5},     # pozisyon yok
        {"symbol": "Y", "side": "AL", "price": 20},
    ]
    r = ct.kopyala(sinyaller, 500.0, kopya_orani=0.2)
    assert r["atlanan"] == 1 and r["islem"] == 1
    assert 99.0 <= r["acik_maliyet"] <= 100.0  # komisyon sonrası net maliyet
    assert r["net_try"] < 0  # yalnız komisyon gideri


def test_gecersiz_girdi():
    assert ct.kopyala([], 1000)["ok"] is False
    assert ct.kopyala([{"symbol": "A", "side": "AL"}], 0)["ok"] is False
    r = ct.kopyala([{"symbol": "", "side": "AL", "price": 1},
                    {"symbol": "A", "side": "BELKI", "price": 1},
                    {"symbol": "A", "side": "AL", "price": 0}], 1000)
    assert r["ok"] is True and r["islem"] == 0 and r["atlanan"] == 3


def test_lider_farki_ve_analiz():
    f = ct.lider_farki(5.0, 3.5)
    assert f["ok"] is True and f["fark_pp"] == -1.5 and f["takipci_daha_iyi"] is False
    assert ct.lider_farki("x", 1)["ok"] is False
    assert ct.analiz()["live_allowed"] is False


def test_uc_noktasi():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.post("/copy/paper", json={
            "sermaye": 1000,
            "sinyaller": [
                {"symbol": "BTC_TRY", "side": "AL", "price": 100},
                {"symbol": "BTC_TRY", "side": "SAT", "price": 110},
            ],
        })
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True and d["kapanan_sayisi"] == 1
        assert d["live_allowed"] is False and d["verdict"] == "NO-GO"
        bos = c.post("/copy/paper", json={})
        assert bos.status_code == 200 and bos.json()["ok"] is False
