"""Saklama politikası testleri — canlı YOK, otomatik silme YOK."""

from __future__ import annotations

import time

from ui import retention_policy as rp


def test_check_file(tmp_path):
    p = tmp_path / "ledger.jsonl"
    p.write_text("{}", encoding="utf-8")
    r = rp.check_file(p, 365)
    assert r["ok"] is True and r["archive_due"] is False
    old = time.time() - 400 * 86400
    import os
    os.utime(p, (old, old))
    assert rp.check_file(p, 365)["archive_due"] is True
    assert rp.check_file(tmp_path / "yok", 365)["ok"] is False


def test_audit(tmp_path):
    (tmp_path / "decision_ledger.jsonl").write_text("{}", encoding="utf-8")
    a = rp.audit(tmp_path)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["files_checked"] >= 1 and a["live_allowed"] is False
