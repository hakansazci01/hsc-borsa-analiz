"""Meta ::DEV16 — uygulama içi değişim bildirimi testleri. Push YOK, NO-GO."""
from __future__ import annotations

from ui import change_notifier as chn


def test_detect_change_and_no_go(tmp_path, monkeypatch):
    monkeypatch.setattr(chn, "LEDGER_PATH", tmp_path / "changes.jsonl")
    # Gerçek veri durumuna BAĞIMLI OLMA — karar/trend kaynağını enjekte et.
    state = {"trend": "bozuluyor"}
    monkeypatch.setattr(chn.da, "audit",
                        lambda: {"ok": True, "by_reason": {"A_neden": 2},
                                 "records": 2})
    monkeypatch.setattr(chn.rh, "series",
                        lambda **_kw: {"ok": True,
                                       "trend": state["trend"], "points": []})

    r1 = chn.detect(now=1000.0)
    assert r1["ok"] is True and r1["has_change"] is False
    assert r1["verdict"] == "NO-GO" and r1["live_allowed"] is False
    assert {"top_reason", "trend"} <= set(r1["state"])

    r2 = chn.detect(now=1001.0)
    assert r2["has_change"] is False  # aynı durum

    state["trend"] = "iyilesiyor"  # kontrollü değişim
    r3 = chn.detect(now=1002.0)
    assert r3["has_change"] is True
    assert any("eğilimi değişti" in c for c in r3["changes"])
    assert chn.audit()["changes"] >= 1
    assert chn.audit()["verdict"] == "NO-GO"


def test_changes_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/changes?limit=10")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["live_allowed"] is False and j["verdict"] == "NO-GO"
    assert isinstance(j["changes"], list) and "state" in j
