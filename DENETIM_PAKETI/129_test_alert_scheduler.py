# -*- coding: utf-8 -*-
"""::DEV141 — alarmlar uygulama kapalıyken de sunucuda değerlendiriliyor."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_run_once_enqueues_for_each_user(monkeypatch):
    from ui import alert_feed, alert_scheduler, audit_log, auth
    from ui import mirror_sequence as ms

    monkeypatch.setattr(auth, "_load_accounts", lambda: {"ahmet": {}})
    monkeypatch.setattr(alert_feed, "pending_symbols", lambda u: ["BTC_TRY"])
    monkeypatch.setattr(alert_feed, "price_map", lambda u: {"BTC_TRY": 101.0})
    fired = [{"id": "x1", "symbol": "BTC_TRY", "direction": "above",
              "threshold": 100, "fired_price": 101.0}]
    monkeypatch.setattr("ui.watch_alerts.evaluate", lambda u, p: fired)
    monkeypatch.setattr(ms, "load_device", lambda u: ms.DEVICE_DESKTOP)
    calls: list[tuple] = []
    monkeypatch.setattr(ms, "enqueue",
                        lambda src, dst, action, payload, user, **kw: calls.append(
                            (src, dst, action, payload, user, kw)))
    audits: list[tuple] = []
    monkeypatch.setattr(audit_log, "append",
                        lambda u, ev, payload: audits.append((u, ev, payload)))

    result = alert_scheduler.run_once()
    assert result["ok"] is True and result["verdict"] == "NO-GO"
    assert result["fired"] == 1 and result["users"] == 1
    assert calls and calls[0][2] == "alert_notify" and calls[0][4] == "ahmet"
    assert audits and audits[0][0] == "ahmet"
    assert audits[0][2]["source"] == "sunucu_zamanlayici"
    # ::DEV173 — kuyruk ve denetim aynı bileşik anahtarı kullanır.
    key = calls[0][5]["idempotency_key"]
    assert key == audits[0][2]["idempotency_key"]
    assert "x1" in key and "BTC_TRY" in key and "ahmet" in key


def test_scheduler_errors_are_observable(monkeypatch):
    from ui import alert_feed, alert_scheduler, auth, mirror_sequence as ms

    monkeypatch.setattr(auth, "_load_accounts", lambda: {"ahmet": {}})
    monkeypatch.setattr(alert_feed, "pending_symbols", lambda u: ["BTC_TRY"])
    monkeypatch.setattr(alert_feed, "price_map",
                        lambda u: (_ for _ in ()).throw(RuntimeError("api down")))
    before = alert_scheduler.status()["errors"]
    result = alert_scheduler.run_once()
    st = alert_scheduler.status()
    assert result["fired"] == 0
    assert st["errors"] == before + 1 and st["last_error"]["kind"] == "RuntimeError"


def test_users_without_pending_alerts_are_skipped(monkeypatch):
    from ui import alert_feed, alert_scheduler, auth

    monkeypatch.setattr(auth, "_load_accounts", lambda: {"ahmet": {}, "biri": {}})
    monkeypatch.setattr(alert_feed, "pending_symbols",
                        lambda u: ["BTC_TRY"] if u == "ahmet" else [])
    called = []
    monkeypatch.setattr(alert_feed, "price_map",
                        lambda u: called.append(u) or {"BTC_TRY": 101.0})
    monkeypatch.setattr("ui.watch_alerts.evaluate", lambda u, p: [])
    result = alert_scheduler.run_once()
    assert called == ["ahmet"]  # ::DEV143 alarmı olmayan hesaba API çağrısı yok
    assert result["fired"] == 0


def test_scheduler_status_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as client:
        r = client.get("/alerts/scheduler-status")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True and data["live_allowed"] is False
    assert "runs" in data and "errors" in data


def test_local_path_uses_shared_dedupe_key():
    """::DEV173 — ana betik yolu da sunucu ile aynı anahtarı üretir."""
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "_ms.notify_key(" in src
    assert "idempotency_key=_key" in src


def test_local_errors_are_observable():
    """::DEV178 — ana betikteki sessiz hatalar denetim durumunda görünür."""
    from ui import alert_scheduler

    before = alert_scheduler.status()["local_errors"]
    alert_scheduler.note_local_error(RuntimeError("yerel hata"))
    st = alert_scheduler.status()
    assert st["local_errors"] == before + 1
    assert st["last_local_error"]["kind"] == "RuntimeError"
    assert st["live_allowed"] is False


def test_local_error_wiring():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert src.count("note_local_error(") >= 2  # tetikleme + teslimat yolu


def test_backend_startup_guard():
    src = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    assert "@app.on_event(\"startup\")" in src
    assert "@app.on_event(\"shutdown\")" in src
    assert "PYTEST_CURRENT_TEST" in src  # testlerde yan etki yok
    assert "alert_scheduler.run_once" in src
    assert "asyncio.to_thread" in src
    assert "_alert_loop(immediate=True)" in src  # ::DEV150 açılışta hemen kontrol
