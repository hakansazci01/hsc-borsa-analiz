"""Meta ::DEV27 — veri tazeliği alarmı testleri. Bayat kanıt geçersiz."""
from __future__ import annotations

from ui import data_freshness as fr


def test_fresh_and_stale(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, "LEDGER", tmp_path / "feed.json")
    now = 1000.0

    fr.mark_verified("BTC_TRY", now=now - 10)
    r = fr.check(now=now)
    assert r["ok"] is True and r["stale"] is False
    assert r["evidence"] == "TAZE" and r["age_sec"] == 10.0
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False

    old = fr.check(now=now, verified_at=now - 1000)
    assert old["ok"] is False and old["stale"] is True
    assert old["evidence"] == "BAYAT"

    assert fr.audit()["verdict"] == "NO-GO"  # audit gerçek saati kullanır, sanal zamanı karıştırma


def test_missing_feed_is_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(fr, "LEDGER", tmp_path / "yok.json")
    r = fr.check(now=1000.0)
    assert r["stale"] is True and r["age_sec"] is None
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_freshness_endpoint(monkeypatch):
    from fastapi.testclient import TestClient

    import backend.app.core.data_freshness as bf
    from backend.app.main import app

    monkeypatch.setattr(bf, "DEFAULT_FILE",
                        __import__("pathlib").Path("C:/Users/hakan/OneDrive/Desktop/al sat boto/users/feed_verified.json"))
    with TestClient(app) as c:
        r = c.get("/freshness")
    assert r.status_code == 200 and r.json()["verdict"] == "NO-GO"
    assert "stale" in r.json() and r.json()["live_allowed"] is False
