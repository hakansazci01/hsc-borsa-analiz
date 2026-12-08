"""Günlük rotasyon testleri — veri kaybı YOK, canlı YOK."""

from __future__ import annotations

import json

from ui import log_rotation as lr


def test_plan_readonly(tmp_path, monkeypatch):
    p = tmp_path / "ledger.jsonl"
    p.write_text("\n".join(json.dumps({"n": i}) for i in range(20)) + "\n",
                 encoding="utf-8")
    monkeypatch.setattr(lr, "WATCHED", (p.name,))
    monkeypatch.setattr(lr.auth, "USERS_DIR", tmp_path)
    before = p.read_text(encoding="utf-8")
    r = lr.plan((p.name,))
    assert r["ok"] is True and r["live_allowed"] is False
    assert p.read_text(encoding="utf-8") == before  # salt okunur


def test_rotate_no_loss(tmp_path, monkeypatch):
    p = tmp_path / "ledger.jsonl"
    rows = [json.dumps({"n": i}) for i in range(50)]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    monkeypatch.setattr(lr.auth, "USERS_DIR", tmp_path)
    r = lr.rotate((p.name,), archive_dir=tmp_path / "archive", keep_lines=10,
                  max_lines=20)
    assert r["ok"] is True and r["moved"] == 1
    # Arşiv dosyası timestampli: glob üzerinden bul
    files = list((tmp_path / "archive").glob("ledger.*.jsonl"))
    kept = p.read_text(encoding="utf-8").splitlines()
    assert len(kept) == 10
    total = len(kept)
    for f in files:
        total += len([x for x in f.read_text(encoding="utf-8").splitlines()
                      if '"_rotation"' not in x])
    assert total == 50  # veri kaybı yok


def test_sha256_hash_chain(tmp_path, monkeypatch):
    """::DEV40 — arşiv SHA256 zinciri bozulmadan doğrulanır."""
    p = tmp_path / "chain.jsonl"
    rows = [json.dumps({"n": i}) for i in range(30)]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    monkeypatch.setattr(lr.auth, "USERS_DIR", tmp_path)
    archive = tmp_path / "archive"
    r = lr.rotate((p.name,), archive_dir=archive, keep_lines=5,
                  max_lines=10, actor="test")
    assert r["ok"] is True and r["moved"] == 1
    assert r["items"][0]["sha256_archived"]
    v = lr.verify(archive)
    assert v["ok"] is True and v["verified"] == 1 and not v["failed"]

    # Kurcalama tespit edilmeli (fail-closed).
    target = next(archive.glob("chain.*.jsonl"))
    txt = target.read_text(encoding="utf-8").splitlines()
    txt[0] = '{"n": 9999}'
    target.write_text("\n".join(txt) + "\n", encoding="utf-8")
    v2 = lr.verify(archive)
    assert v2["ok"] is False and v2["failed"]
    assert lr.audit()["live_allowed"] is False


def test_audit_no_go():
    a = lr.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False


def test_archive_status_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/archive/status")
    assert r.status_code == 200 and r.json()["ok"] is True
    j = r.json()
    assert j["verdict"] == "NO-GO" and j["live_allowed"] is False
    assert "hash_chain_ok" in j and "hash_verified" in j
