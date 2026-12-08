"""Meta ::DEV61 — kanıt zinciri doğrulama, salt okunur, GO vermez."""
from __future__ import annotations

from ui import evidence_chain as ec


def test_verify_contract():
    r = ec.verify()
    assert r["ok"] in (True, False)
    assert r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert len(r["checks"]) >= 4
    for c in r["checks"]:
        assert {"name", "ok", "detail"} <= set(c)
    assert isinstance(r["failed"], list)
    assert "çalıştırma YOK" in r["reason"]


def test_failure_detected(tmp_path, monkeypatch):
    def broken():
        return {"ok": False, "reason": "zincir bozuk"}

    monkeypatch.setattr(ec.log_rotation, "verify", broken)
    r = ec.verify()
    assert r["ok"] is False and "Append-only arşiv SHA256 zinciri" in r["failed"]
    assert r["go"] is False and r["verdict"] == "NO-GO"


def test_write_report(tmp_path, monkeypatch):
    target = tmp_path / "KANIT_ZINCIRI_RAPORU.md"
    monkeypatch.setattr(ec, "REPORT", target)
    r = ec.write_report()
    assert r["ok"] in (True, False) and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["checks"] >= 4
    text = target.read_text(encoding="utf-8")
    assert "KANIT ZİNCİRİ DOĞRULAMA RAPORU" in text
    assert "go=False" in text and "NO-GO" in text


def test_endpoints():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        g = c.get("/evidence-chain")
        p = c.post("/evidence-chain/report")
    assert g.status_code == 200 and g.json()["verdict"] == "NO-GO"
    assert g.json()["go"] is False and "checks" in g.json()
    assert p.status_code == 200 and p.json()["verdict"] == "NO-GO"
    assert p.json()["ok"] in (True, False)
