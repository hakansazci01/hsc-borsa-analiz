"""Meta ::DEV44 — kağıt üstü deney planı testleri. Otomatik çalıştırma YOK."""
from __future__ import annotations

from ui import experiment_plan as ep


def test_plan_never_go_never_auto_run():
    r = ep.snapshot()
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["auto_run"] is False
    assert r["experiment_count"] == 7
    assert r["version"] == ep.VERSION
    assert isinstance(r["total_trials"], int) and r["total_trials"] > 0
    assert "otomatik çalıştırılmaz" in r["reason"]


def test_every_gap_has_full_plan():
    r = ep.snapshot()
    codes = [e["code"] for e in r["experiments"]]
    # ::DEV43'teki 7 eşiğin tamamı kapsanmalı.
    for code in ("DSR ≥ 0.95", "PBO < 0.10", "OOS NET expectancy > 0",
                 "İşlem sayısı ≥ 30", "Maks drawdown ≤ %20",
                 "Veri taze", "Regresyon alarmı yok"):
        assert code in codes
    for e in r["experiments"]:
        for key in ("backtest", "walk_forward", "data_window", "trials",
                    "success_criterion", "evidence_fields"):
            assert key in e
        assert isinstance(e["trials"], int) and e["trials"] >= 0
        assert isinstance(e["evidence_fields"], list) and e["evidence_fields"]
        assert e["backtest"].get("live") is False
        assert e["backtest"].get("net_only", True) is True


def test_plan_deterministic():
    a, b = ep.snapshot(), ep.snapshot()
    assert a == b  # rastgelelik / canlı saat YOK


def test_evidence_template_and_validation():
    t = ep.EVIDENCE_TEMPLATE
    for key in ("run_id", "config_hash", "trials", "net_after_fee",
                "dsr", "pbo", "fingerprint", "verdict", "live_allowed",
                "auto_run"):
        assert key in t
    assert t["live_allowed"] is False and t["auto_run"] is False
    assert t["verdict"] == "NO-GO"

    valid = {k: (dict(v) if isinstance(v, dict) else v) for k, v in t.items()}
    r = ep.validate_evidence(valid)
    assert r["ok"] is True and r["live_allowed"] is False

    # Eksik alan / canlı bayrağı / GO verdict fail-closed.
    bad = dict(valid)
    bad.pop("fingerprint")
    assert ep.validate_evidence(bad)["ok"] is False
    bad2 = dict(valid)
    bad2["live_allowed"] = True
    assert ep.validate_evidence(bad2)["ok"] is False
    bad3 = dict(valid)
    bad3["auto_run"] = True
    assert ep.validate_evidence(bad3)["ok"] is False
    bad4 = dict(valid)
    bad4["verdict"] = "GO"
    assert ep.validate_evidence(bad4)["ok"] is False
    assert ep.validate_evidence("rastgele")["ok"] is False


def test_experiment_plan_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/experiment-plan")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["go"] is False and j["verdict"] == "NO-GO"
    assert j["live_allowed"] is False and j["auto_run"] is False
    assert j["experiment_count"] == 7
