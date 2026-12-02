# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV81 — anlık veri: zaman dilimi tazeliği + güvenli yeniden deneme."""
from __future__ import annotations

from ui import data_freshness as fr


def test_timeframe_thresholds_fail_closed():
    assert fr.check_timeframe("1m", 100)["ok"] is True
    assert fr.check_timeframe("1m", 121)["ok"] is False
    assert fr.check_timeframe("1h", 3500)["ok"] is True
    assert fr.check_timeframe("1d", 172801)["ok"] is False
    missing = fr.check_timeframe("15m", None)
    assert missing["ok"] is False and missing["evidence"] == "BAYAT"
    unknown = fr.check_timeframe("bilinmeyen", 10)
    assert unknown["tf"] == "bilinmeyen" and unknown["ok"] is False
    assert unknown["reason"] == "zaman_dilimi_tanınmadı"
    for r in (fr.check_timeframe("1m", 10), missing):
        assert r["go"] is False and r["verdict"] == "NO-GO"
        assert r["live_allowed"] is False


def test_retry_succeeds_and_reports_attempts():
    slept: list[float] = []
    calls = {"n": 0}

    def _flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("geçici")
        return {"price": 1}

    r = fr.fetch_retry(_flaky, base_delay=0.25, sleep=slept.append)
    assert r["ok"] is True and r["attempts"] == 3
    assert r["delays"] == [0.25, 0.5] and slept == [0.25, 0.5]
    assert r["errors"] == ["TimeoutError", "TimeoutError"]
    assert r["value"] == {"price": 1}


def test_retry_fails_closed_and_caps_delay():
    slept: list[float] = []

    def _down():
        raise ConnectionError("ağ yok")

    r = fr.fetch_retry(_down, attempts=3, base_delay=1000, sleep=slept.append)
    assert r["ok"] is False and r["attempts"] == 3
    assert r["delays"] == [fr.MAX_RETRY_DELAY, fr.MAX_RETRY_DELAY]
    assert r["reason"] == "ConnectionError"
    assert r["go"] is False and r["verdict"] == "NO-GO"
    assert slept == [fr.MAX_RETRY_DELAY, fr.MAX_RETRY_DELAY]


def test_endpoints():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        p = c.get("/data/freshness/policy")
        f = c.get("/data/freshness/check?interval=1m&age_sec=999")
    assert p.status_code == 200 and p.json()["max_delay_sec"] == fr.MAX_RETRY_DELAY
    assert f.status_code == 200 and f.json()["ok"] is False
    assert f.json()["verdict"] == "NO-GO" and f.json()["live_allowed"] is False
