# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV89 — dağıtım öncesi hızlı kontrol listesi."""
from __future__ import annotations

from pathlib import Path

from ui import deploy_checklist as dc

ROOT = Path(__file__).resolve().parent.parent


def test_contract_and_evidence():
    s = dc.snapshot()
    assert s["ok"] is True and s["go"] is False and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False
    assert s["total"] >= 7
    assert len(s["checks"]) == s["total"]
    for row in s["checks"]:
        assert {"kontrol", "ok", "detay"} <= set(row)
        assert "hash" not in str(row).lower() and "salt" not in str(row).lower()
    names = {r["kontrol"] for r in s["checks"]}
    assert "İki kilit kapalı" in names and "EXE ana giriş gömülü" in names
    assert "Emir yolları kapılı" in names
    assert "Paper sınırı açıkça yazılı" in names  # ::DEV168
    assert "QA kanıtı kod sürümüyle eşleşiyor" in names  # ::DEV176


def test_qa_fingerprint_parsing():
    """::DEV176 — footer yoksa eşleşme yok, eski id reddedilir."""
    good = "Replay parmak izi: abc123456789 (::DEV171 — kanıtın kod sürümü)"
    assert dc._qa_fp_matches(good, "abc123456789") is True
    assert dc._qa_fp_matches(good, "xyz000000000") is False
    assert dc._qa_fp_matches("Sayfa: 31 · hatalı: 0", "abc123456789") is False


def test_kill_switch_blocks_readiness(tmp_path, monkeypatch):
    from ui import order_gate

    k = tmp_path / "KILL_SWITCH"
    k.write_text("KILL", encoding="utf-8")
    monkeypatch.setattr(order_gate, "KILL_FILE", k)
    s = dc.snapshot()
    row = next(r for r in s["checks"] if r["kontrol"] == "Kill-switch / HALT yok")
    assert row["ok"] is False
    assert s["ready"] is False


def test_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/deploy/checklist")
    assert r.status_code == 200
    assert r.json()["verdict"] == "NO-GO" and "checks" in r.json()
