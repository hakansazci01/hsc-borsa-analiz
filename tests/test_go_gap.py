"""Meta ::DEV43 — GO açık hesap testleri. Rapor GO VERMEZ."""
from __future__ import annotations

from ui import go_gap as gg


def test_report_never_go():
    r = gg.report()
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert isinstance(r["criteria"], list) and len(r["criteria"]) >= 6
    for row in r["criteria"]:
        assert {"code", "current", "target", "delta", "pass"} <= set(row)
    assert isinstance(r["gap_count"], int) and r["gap_count"] >= 0
    assert isinstance(r["next_evidence"], list)
    assert gg.audit()["go"] is False


def test_evidence_link_does_not_close_gap(tmp_path, monkeypatch):
    """Meta ::DEV48 — kanıt girildi işareti eşiği DOĞRULAMAZ, GO sabit kalır."""
    from ui import experiment_log as elog, experiment_plan as ep

    monkeypatch.setattr(elog.auth, "USERS_DIR", tmp_path)
    ev = {k: (dict(v) if isinstance(v, dict) else v)
          for k, v in ep.EVIDENCE_TEMPLATE.items()}
    ev.update({"run_id": "dsr-run", "at": "2026-11-25T23:30:00",
               "config_hash": "abc", "fingerprint": "fp1",
               "criterion": "DSR ≥ 0.95", "dsr": 0.96,
               "verdict": "NO-GO", "live_allowed": False, "auto_run": False})
    assert elog.record(ev)["ok"] is True

    r = gg.report()
    assert r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert r["evidence_entered"] >= 1
    dsr_row = next(x for x in r["criteria"] if x["code"] == "DSR ≥ 0.95")
    assert dsr_row["user_evidence"]["entered"] is True
    assert dsr_row["user_evidence"]["count"] == 1
    assert "doğrulanmadı" in dsr_row["user_evidence"]["status"]
    assert dsr_row["pass"] is False  # kanıt girildi ama eşik hâlâ başarısız
    assert "doğrulanmış sayılmaz" in r["evidence_note"]


def test_go_gap_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/go-gap")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["go"] is False and j["verdict"] == "NO-GO"
    assert j["live_allowed"] is False
