"""Meta ::DEV10 + Gemini — karar denetim izi testleri. NO-GO, secret YOK."""
from __future__ import annotations

from ui import decision_audit as da


def test_record_recent_and_dedup(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "LEDGER_PATH", tmp_path / "decisions.jsonl")
    r1 = da.record(reason_code="net<=0", net=-12.5, device="mobil", now=1000.0)
    assert r1["ok"] is True and r1["recorded"] is True
    r2 = da.record(reason_code="net<=0", net=-12.5, device="mobil", now=1001.0)
    assert r2["recorded"] is False and r2["reason"] == "tekrar"  # 60 sn dedup
    r3 = da.record(reason_code="hodl_yenilemedi", net=-3.0, now=2000.0)
    assert r3["recorded"] is True

    rows = da.recent(10)
    assert len(rows) == 2
    assert rows[0]["reason_code"] == "hodl_yenilemedi"
    assert all(r["status"] == "NO-GO" and r["live_allowed"] is False for r in rows)
    assert all("fingerprint" in r and "device" in r for r in rows)


def test_audit_is_no_go(tmp_path, monkeypatch):
    monkeypatch.setattr(da, "LEDGER_PATH", tmp_path / "decisions.jsonl")
    da.record(reason_code="net<=0", net=-1, now=1000.0)
    a = da.audit()
    assert a["ok"] is True and a["go"] is False and a["verdict"] == "NO-GO"
    assert a["records"] == 1 and "net<=0" in a["by_reason"]
    assert a["live_allowed"] is False


def test_decisions_endpoint(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import backend.app.core.decision_audit as bda
    from backend.app.main import app

    ledger = tmp_path / "decisions.jsonl"
    ledger.write_text(
        '{"id":"x","at":"2026","device":"mobil","status":"NO-GO",'
        '"reason_code":"net<=0","net":-1,"fingerprint":"abc"}\n',
        encoding="utf-8")
    monkeypatch.setenv("HSC_DECISIONS_FILE", str(ledger))
    with TestClient(app) as c:
        r = c.get("/decisions?limit=5")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["verdict"] == "NO-GO" and r.json()["live_allowed"] is False
    assert r.json()["decisions"][0]["reason_code"] == "net<=0"
