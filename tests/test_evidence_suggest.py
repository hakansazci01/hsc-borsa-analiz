"""Meta ::DEV51 — kanıt formu akıllı doldurma. Önerir, KAYDETMEZ, GO vermez."""
from __future__ import annotations

from ui import evidence_suggest as es
from ui import experiment_log as el
from ui import experiment_plan as ep


def test_suggestion_contract(tmp_path, monkeypatch):
    monkeypatch.setattr(el.auth, "USERS_DIR", tmp_path)
    # Testi bağımsız yap: GO raporundaki "current" değeri başka testlerin
    # bıraktığı kayıtlara bağlı kalmasın (sıraya bağımlı kırılganlık).
    monkeypatch.setattr(
        es.gg, "report",
        lambda: {"criteria": [{"code": "DSR ≥ 0.95", "current": 0.42}]})
    r = es.suggest("DSR ≥ 0.95")
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["auto_run"] is False
    assert r["requires_user_confirmation"] is True
    s = r["suggestions"]
    assert s["criterion"] == "DSR ≥ 0.95"
    assert s["run_id"].startswith("paper-")
    assert s["trials"] == 200
    assert s["dsr"] is not None and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["auto_run"] is False
    for key in ep.EVIDENCE_TEMPLATE:
        assert key in s
    # Salt öneri — hiçbir kanıt kaydı yazılmaz.
    assert not (tmp_path / el.LEDGER_FILENAME).exists()


def test_unknown_criterion_fail_closed():
    r = es.suggest("bilinmeyen eşik")
    assert r["ok"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False


def test_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/evidence/suggest?criterion=PBO%20%3C%200.10")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["go"] is False
    assert j["live_allowed"] is False and j["auto_run"] is False
    assert j["suggestions"]["criterion"] == "PBO < 0.10"
