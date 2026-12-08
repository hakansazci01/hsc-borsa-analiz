"""Meta ::DEV62 — kanıt arşivi + SHA256 manifest, GO VERMEZ."""
from __future__ import annotations

import json
import zipfile

from ui import evidence_archive as ea


def test_build_and_manifest(tmp_path, monkeypatch):
    target = tmp_path / "DENETIM_KANIT_ARSIVI.zip"
    monkeypatch.setattr(ea, "ARCHIVE", target)
    r = ea.build()
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False and r["files"] >= 1
    assert target.exists() and len(r["sha256"]) == 64 and len(r["chain"]) == 64
    with zipfile.ZipFile(target) as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        manifest = json.loads(zf.read("manifest.json"))
    assert manifest["go"] is False and manifest["verdict"] == "NO-GO"
    assert manifest["live_allowed"] is False
    assert manifest["files"] and len(manifest["chain"]) == 64
    for e in manifest["files"]:
        assert {"path", "size", "sha256"} <= set(e)


def test_snapshot(tmp_path, monkeypatch):
    target = tmp_path / "DENETIM_KANIT_ARSIVI.zip"
    monkeypatch.setattr(ea, "ARCHIVE", target)
    s = ea.snapshot()
    assert s["exists"] is False and s["verdict"] == "NO-GO"
    ea.build()
    s2 = ea.snapshot()
    assert s2["exists"] is True and s2["live_allowed"] is False
    assert len(s2["sha256"]) == 64


def test_endpoints():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        g = c.get("/evidence-archive")
        b = c.post("/evidence-archive/build")
    assert g.status_code == 200 and g.json()["verdict"] == "NO-GO"
    assert b.status_code == 200 and b.json()["verdict"] == "NO-GO"
    assert b.json()["ok"] is True and b.json()["go"] is False
