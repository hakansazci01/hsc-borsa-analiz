# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV98 — senkron izleme listesi ve fiyat alarmı."""
from __future__ import annotations

from pathlib import Path

import pytest

from ui import watch_alerts as wa

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(wa, "STATE_FILE", tmp_path / "watch_alerts.json")
    return tmp_path


def test_watchlist_user_scoped_and_safety(store):
    wa.add_symbol("ahmet", "BTC_TRY")
    wa.add_symbol("ahmet", "BTC_TRY")  # tekrar eklenmez
    assert wa.snapshot("ahmet")["symbols"] == ["BTC_TRY"]
    assert wa.snapshot("biri")["symbols"] == []
    s = wa.snapshot("ahmet")
    assert s["go"] is False and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False


def test_alerts_validate_and_evaluate(store):
    wa.add_alert("ahmet", "BTC_TRY", "above", 100)
    wa.add_alert("ahmet", "BTC_TRY", "below", "bozuk")  # RED
    wa.add_alert("ahmet", "BTC_TRY", "yatay", 50)       # RED
    assert len(wa.snapshot("ahmet")["alerts"]) == 1

    fired = wa.evaluate("ahmet", {"BTC_TRY": 101})
    assert len(fired) == 1 and fired[0]["direction"] == "above"
    assert wa.evaluate("ahmet", {"BTC_TRY": 200}) == []  # tek sefer
    assert wa.snapshot("ahmet")["alerts"][0]["triggered"] is True


def test_below_threshold(store):
    wa.add_alert("ahmet", "ETH_TRY", "below", 90)
    assert wa.evaluate("ahmet", {"ETH_TRY": 89.9})[0]["symbol"] == "ETH_TRY"
    assert wa.snapshot("biri")["alerts"] == []


def test_management_remove_and_clear(store):
    wa.add_symbol("ahmet", "BTC_TRY")
    wa.add_symbol("ahmet", "ETH_TRY")
    wa.add_alert("ahmet", "BTC_TRY", "above", 10)
    wa.add_alert("ahmet", "ETH_TRY", "above", 20)
    wa.evaluate("ahmet", {"BTC_TRY": 11})
    s = wa.snapshot("ahmet")
    assert s["alerts"][0]["triggered"] is True
    assert len(wa.clear_triggered("ahmet")["alerts"]) == 1  # diğeri bekliyor
    aid = wa.snapshot("ahmet")["alerts"][0]["id"]
    assert wa.remove_alert("ahmet", aid)["alerts"] == []
    assert wa.remove_symbol("ahmet", "ETH_TRY")["symbols"] == ["BTC_TRY"]
    assert wa.snapshot("biri")["symbols"] == []


def test_cross_user_deletion_is_impossible(store):
    """IDOR kanıtı: B, A'nın alarmını/sembolunu silemez."""
    wa.add_symbol("ahmet", "BTC_TRY")
    wa.add_alert("ahmet", "BTC_TRY", "above", 10)
    aid = wa.snapshot("ahmet")["alerts"][0]["id"]

    wa.remove_alert("biri", aid)
    wa.remove_symbol("biri", "BTC_TRY")

    assert wa.snapshot("biri")["symbols"] == []
    assert wa.snapshot("biri")["alerts"] == []
    a = wa.snapshot("ahmet")
    assert a["symbols"] == ["BTC_TRY"]
    assert a["alerts"][0]["id"] == aid  # A'nın kaydı dokunulmadı


def test_history_and_csv(store):
    wa.add_alert("ahmet", "BTC_TRY", "above", 10)
    wa.add_alert("biri", "ETH_TRY", "above", 5)
    wa.evaluate("ahmet", {"BTC_TRY": 11})
    h = wa.history("ahmet")
    assert len(h) == 1 and h[0]["symbol"] == "BTC_TRY"
    assert h[0]["fired_price"] == 11  # ::DEV126 tetikleyen gerçek fiyat
    assert wa.history("biri") == []
    csv = wa.to_csv("ahmet")
    assert csv.startswith("\ufeff")  # ::DEV131 Excel Türkçe karakterler
    assert "Varlık,Koşul,Eşik" in csv and "Gerçekleşen fiyat" in csv
    assert "BTC_TRY" in csv and ",11" in csv
    assert "ETH_TRY" not in csv


def test_history_endpoints(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from ui import mobile_session

    monkeypatch.setattr(mobile_session, "verify_token",
                        lambda t: "ahmet" if t == "x" else None)
    monkeypatch.setattr(wa, "STATE_FILE", Path("users/test_watch_history.json"))
    with TestClient(app) as c:
        h = c.get("/watchlist/history?token=x")
        e = c.get("/watchlist/export?token=x")
        bad = c.get("/watchlist/history")
    assert h.status_code == 200 and h.json()["verdict"] == "NO-GO"
    assert "history" in h.json() and "csv" in e.json()
    assert bad.json()["ok"] is False


def test_ui_uses_validation():
    panel = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "wa.validate(_s, _d, _t)" in panel
    assert "st.warning(_reason" in panel


def test_validation_messages_are_plain_turkish():
    assert wa.validate("BTC_TRY", "above", 100) == (True, "")
    ok, msg = wa.validate("BTC_TRY", "above", 0)
    assert ok is False and msg == "Eşik fiyatı sıfırdan büyük olmalı."
    ok, msg = wa.validate("", "above", 10)
    assert ok is False and msg == "Lütfen bir varlık seçin."
    ok, msg = wa.validate("BTC_TRY", "above", "abc")
    assert ok is False and "geçerli" in msg


def test_endpoint_rejects_invalid_alert(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from ui import mobile_session

    monkeypatch.setattr(mobile_session, "verify_token",
                        lambda t: "ahmet" if t == "x" else None)
    monkeypatch.setattr(wa, "STATE_FILE", tmp_path / "watch.json")
    with TestClient(app) as c:
        zero = c.post("/watchlist/alert", json={"token": "x",
                                                "symbol": "BTC_TRY",
                                                "direction": "above",
                                                "threshold": 0})
        empty = c.post("/watchlist/alert", json={"token": "x", "symbol": "",
                                                 "direction": "above",
                                                 "threshold": 10})
    assert zero.json()["ok"] is False and zero.json()["reason"] == "gecersiz_alarm"
    assert "sıfırdan büyük" in zero.json()["message"]
    assert empty.json()["ok"] is False
    assert wa.snapshot("ahmet")["alerts"] == []


def test_cross_process_lock_is_wired():
    src = (ROOT / "ui" / "watch_alerts.py").read_text(encoding="utf-8")
    assert "def _cross_lock()" in src
    assert "os.O_CREAT | os.O_EXCL" in src
    assert "with _cross_lock():" in src
    assert "watch_alerts.lock" in src
    assert 'raise RuntimeError("watch_alerts: yazma kilidi alınamadı")' in src
    assert "fail-open" not in src  # kilitsiz yazmaya izin yok


def test_concurrent_writes_lose_nothing(store):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(
            lambda i: wa.add_alert("ahmet", "BTC_TRY", "above", 10 + i),
            range(24)))
    assert len(wa.snapshot("ahmet")["alerts"]) == 24  # ::DEV132


def test_alert_ids_are_unique_even_in_same_second(store):
    wa.add_alert("ahmet", "BTC_TRY", "above", 10)
    wa.add_alert("ahmet", "BTC_TRY", "above", 20)
    ids = [a["id"] for a in wa.snapshot("ahmet")["alerts"]]
    assert len(ids) == 2 and len(set(ids)) == 2  # ::DEV128


def test_update_alert_rearms_and_is_user_scoped(store):
    wa.add_alert("ahmet", "BTC_TRY", "above", 10)
    aid = wa.snapshot("ahmet")["alerts"][0]["id"]
    wa.evaluate("ahmet", {"BTC_TRY": 11})
    assert wa.snapshot("ahmet")["alerts"][0]["triggered"] is True

    # Başka kullanıcı aynı id'yi değiştiremez.
    wa.update_alert("biri", aid, 999)
    assert wa.snapshot("ahmet")["alerts"][0]["triggered"] is True

    wa.update_alert("ahmet", aid, 20)
    row = wa.snapshot("ahmet")["alerts"][0]
    assert row["threshold"] == 20 and row["triggered"] is False
    assert "fired_at" not in row
    assert wa.update_alert("ahmet", aid, 0)["alerts"][0]["threshold"] == 20


def test_endpoints(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from ui import mobile_session

    monkeypatch.setattr(mobile_session, "verify_token",
                        lambda t: "ahmet" if t == "x" else None)
    monkeypatch.setattr(wa, "STATE_FILE", Path("users/test_watch_alerts.json"))
    with TestClient(app) as c:
        s = c.get("/watchlist?token=x")
        a = c.post("/watchlist/alert", json={"token": "x", "symbol": "BTC_TRY",
                                             "direction": "above", "threshold": 5})
        bad = c.get("/watchlist")
    assert s.status_code == 200 and s.json()["verdict"] == "NO-GO"
    assert a.status_code == 200 and len(a.json()["alerts"]) >= 1
    assert bad.json()["ok"] is False
