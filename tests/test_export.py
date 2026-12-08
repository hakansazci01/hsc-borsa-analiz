"""Meta ::DEV18 — salt okunur CSV/JSON dışa aktarma testleri. Yazma YOK."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from backend.app.core import export as ex

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def ledgers(tmp_path, monkeypatch):
    dec = tmp_path / "decisions.jsonl"
    port = tmp_path / "portfolio.jsonl"
    dec.write_text(json.dumps({"id": "x", "at": "2026-11-25T10:00:00",
        "device": "mobil", "status": "NO-GO", "reason_code": "net<=0",
        "net": -12.5, "gross": None, "fingerprint": "abc", "note": "n"}) + "\n",
        encoding="utf-8")
    port.write_text(json.dumps({"symbol": "BTC_TRY", "at": "2026-11-25T10:00:00",
        "net": -10.0, "hodl_net": -5.0}) + "\n", encoding="utf-8")
    monkeypatch.setenv("HSC_DECISIONS_FILE", str(dec))
    monkeypatch.setenv("HSC_PORTFOLIO_FILE", str(port))
    return dec, port


def test_json_export_contract(ledgers):
    data = json.loads(ex.to_json())
    assert data["ok"] is True and data["verdict"] == "NO-GO"
    assert data["live_allowed"] is False
    assert data["counts"]["decisions"] == 1 and data["counts"]["portfolio"] == 1
    assert data["decisions"][0]["reason_code"] == "net<=0"
    assert data["portfolio"][0]["symbol"] == "BTC_TRY"
    assert "secret" not in json.dumps(data).lower()


def test_csv_export_headers(ledgers):
    csv = ex.to_csv()
    assert "section,id,at,device,status,reason_code,net,gross,fingerprint,note" in csv
    assert "decision,x,2026-11-25T10:00:00,mobil,NO-GO,net<=0" in csv
    assert "portfolio,BTC_TRY" in csv


def test_no_write_capability():
    tree = ast.parse((ROOT / "backend" / "app" / "core" / "export.py")
                     .read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) \
                else getattr(node.func, "id", "")
            assert name not in {"write_text", "open", "unlink", "mkdir"}


def test_export_endpoint(ledgers):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        j = c.get("/export?format=json")
        csv = c.get("/export?format=csv")
    assert j.status_code == 200 and json.loads(j.text)["ok"] is True
    assert csv.status_code == 200 and "reason_code" in csv.text
