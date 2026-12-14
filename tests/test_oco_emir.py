"""OCO / koruyucu çift testleri (ağ yok, emir yok)."""
from __future__ import annotations

from ui import oco_emir as oco


def test_plan_iki_bacak_ve_grup():
    p = oco.plan("BTC_TRY", "BUY", 1.0, 100.0, 95.0, hedef=110.0)
    assert p["ok"] is True and p["oco"] is True
    assert len(p["bacaklar"]) == 2
    b1, b2 = p["bacaklar"]
    assert b1["oco_grup"] == b2["oco_grup"] == p["oco_grup"]
    assert b1["kardes"] == b2["bacak_id"] and b2["kardes"] == b1["bacak_id"]
    assert b1["type"] == "STOP_LOSS" and b2["type"] == "TAKE_PROFIT"
    assert p["live_allowed"] is False and p["go"] is False


def test_plan_gecersiz_yon_fail_closed():
    assert oco.plan("BTC_TRY", "BUY", 1.0, 100.0, 105.0)["ok"] is False
    assert oco.plan("BTC_TRY", "SELL", 1.0, 100.0, 95.0)["ok"] is False
    assert oco.plan("BTC_TRY", "BUY", 0, 100.0, 95.0)["ok"] is False


def test_oco_durumu_tam_eksik():
    emirler = [
        {"symbol": "BTC_TRY", "orderId": "1", "type": "STOP_LOSS"},
        {"symbol": "BTC_TRY", "orderId": "2", "type": "TAKE_PROFIT"},
        {"symbol": "ETH_TRY", "orderId": "3", "type": "STOP_LOSS"},
        {"symbol": "SOL_TRY", "orderId": "4", "type": "LIMIT"},
    ]
    r = oco.oco_durumu(emirler)
    assert r["ok"] is True and r["okunan"] == 4
    sv = {s["symbol"]: s for s in r["semboller"]}
    assert sv["BTC_TRY"]["durum"] == "tam"
    assert sv["ETH_TRY"]["durum"] == "tp_eksik"
    assert sv["SOL_TRY"]["durum"] == "stop_eksik"
    assert r["tam"] == 1 and r["eksik"] == 2
    assert r["live_allowed"] is False and r["verdict"] == "NO-GO"


def test_oco_durumu_bos_ve_bozuk():
    bos = oco.oco_durumu([])
    assert bos["ok"] is False and bos["semboller"] == []
    bozuk = oco.oco_durumu([None, "x", {"orderId": "1"}])
    assert bozuk["ok"] is False  # sembolsüz kayıt sayılmaz
    assert oco.analiz()["live_allowed"] is False
