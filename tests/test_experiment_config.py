"""Meta ::DEV52 — ilk kağıt üstü deneme yapılandırması. ÇALIŞTIRMA YOK, GO YOK."""
from __future__ import annotations

import json

from ui import auth
from ui import experiment_config as ec
from ui import experiment_plan as ep


def test_build_deterministic_and_safe():
    code = "DSR ≥ 0.95"
    a, b = ec.build(code), ec.build(code)
    assert a == b
    assert a["ok"] is True and a["go"] is False and a["verdict"] == "NO-GO"
    assert a["live_allowed"] is False and a["auto_run"] is False
    assert a["executable"] is False and a["requires_user_confirmation"] is True
    assert a["criterion"] == code
    cfg = a["config"]
    assert cfg["paper_only"] is True and cfg["live"] is False
    assert cfg["trials"] == 200 and "success_criterion" in cfg
    sk = a["evidence_skeleton"]
    for key in ep.EVIDENCE_TEMPLATE:
        assert key in sk
    assert sk["criterion"] == code and sk["net_after_fee"] is None
    assert sk["live_allowed"] is False and sk["auto_run"] is False
    assert len(a["next_steps"]) >= 3


def test_nearest_and_unknown():
    code = ec.nearest()
    assert code in [e["code"] for e in ep.EXPERIMENTS]
    bad = ec.build("bilinmeyen eşik")
    assert bad["ok"] is False and bad["verdict"] == "NO-GO"
    assert bad["live_allowed"] is False


def test_save_load(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    r = ec.save("PBO < 0.10")
    assert r["ok"] is True and r["go"] is False and r["auto_run"] is False
    p = tmp_path / ec.CONFIG_DIR / "pbo-0-10.json"
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["go"] is False and data["executable"] is False
    loaded = ec.load("PBO < 0.10")
    assert loaded["ok"] is True and loaded["verdict"] == "NO-GO"
    assert ec.load("yok")["ok"] is False


def test_endpoints(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    with TestClient(app) as c:
        n = c.get("/experiment-config/nearest")
        b = c.get("/experiment-config?criterion=DSR%20%E2%89%A5%200.95")
        s = c.post("/experiment-config", json={"criterion": "PBO < 0.10"})
        l = c.get("/experiment-config/load?criterion=PBO%20%3C%200.10")
    assert n.status_code == 200 and n.json()["verdict"] == "NO-GO"
    assert b.status_code == 200 and b.json()["executable"] is False
    assert s.status_code == 200 and s.json()["ok"] is True
    assert s.json()["go"] is False and s.json()["auto_run"] is False
    assert l.status_code == 200 and l.json()["go"] is False
