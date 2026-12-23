"""Çizim seviyesi → alarm köprüsü: emir yok, NO-GO korunur."""
from __future__ import annotations

from ui import chart_alarm as ca
from ui import watch_alerts as wa


def _izole(tmp_path, monkeypatch):
    monkeypatch.setattr(wa, "STATE_FILE", tmp_path / "watch_alerts.json")
    monkeypatch.setattr(wa, "_LOCK_PATH", tmp_path / "watch_alerts.lock")


def test_yon_ust_alt_esit():
    assert ca.yon(110, 100) == "above"
    assert ca.yon(90, 100) == "below"
    assert ca.yon(100, 100) == "below"


def test_giris_yoksa_alarm_kurulmaz(tmp_path, monkeypatch):
    _izole(tmp_path, monkeypatch)
    r = ca.alarm_kur(None, "THYAO", 100, 90)
    assert r == {"ok": False, "kod": "giris_gerekli", "yon": None}
    assert wa.snapshot("anon")["alerts"] == []


def test_gecersiz_seviye(tmp_path, monkeypatch):
    _izole(tmp_path, monkeypatch)
    assert ca.alarm_kur("hakan", "THYAO", "abc", 90)["kod"] == "gecersiz"
    assert ca.alarm_kur("hakan", "THYAO", 0, 90)["kod"] == "gecersiz"
    assert ca.alarm_kur("hakan", "", 100, 90)["kod"] == "gecersiz"


def test_seviye_alarm_defterine_yazilir(tmp_path, monkeypatch):
    _izole(tmp_path, monkeypatch)
    r = ca.alarm_kur("hakan", "thyao", 120.5, 100)
    assert r["ok"] is True and r["yon"] == "above"
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    alarmlar = wa.snapshot("hakan")["alerts"]
    assert len(alarmlar) == 1
    assert alarmlar[0]["symbol"] == "THYAO"
    assert alarmlar[0]["direction"] == "above"
    assert alarmlar[0]["threshold"] == 120.5
    assert alarmlar[0]["triggered"] is False


def test_alt_seviye_below_olur(tmp_path, monkeypatch):
    _izole(tmp_path, monkeypatch)
    r = ca.alarm_kur("hakan", "GARAN", 80, 100)
    assert r["yon"] == "below"
    assert wa.snapshot("hakan")["alerts"][0]["direction"] == "below"
