"""Yedekleme/felaket kurtarma testleri — geri yükleme doğrulaması."""

from __future__ import annotations

import json

from ui import backup_recovery as br


def test_create_verify_restore(tmp_path):
    src = tmp_path / "users"
    src.mkdir()
    (src / "decision_ledger.jsonl").write_text('{"decision":"grid"}\n', encoding="utf-8")
    (src / "session_commands.json").write_text('{"commands":[]}', encoding="utf-8")
    root = tmp_path / "backups"
    b = br.create_backup(user_dir=src, root=root)
    assert b["ok"] is True and b["files"] == 2
    v = br.verify_backup(root)
    assert v["ok"] is True and v["valid"] is True and len(v["corrupt"]) == 0
    target = tmp_path / "restore"
    r = br.restore_test(root, target)
    assert r["ok"] is True and r["restored_files"] == 2
    assert (target / "decision_ledger.jsonl").exists()


def test_restore_accepts_single_backup_dir(tmp_path):
    """::ONAY25 — kök yerine tek yedek klasörü verilince yanıltıcı hata olmasın."""
    src = tmp_path / "users"
    src.mkdir()
    (src / "decision_ledger.jsonl").write_text('{"decision":"grid"}\n', encoding="utf-8")
    root = tmp_path / "backups"
    b = br.create_backup(user_dir=src, root=root)
    single = br.verify_backup(root)["path"]
    v = br.verify_backup(single)
    assert v["ok"] is True and v["valid"] is True
    r = br.restore_test(single, tmp_path / "restore_single")
    assert r["ok"] is True and r["restored_files"] == 1


def test_corrupt_backup_detected(tmp_path):
    src = tmp_path / "users"
    src.mkdir()
    (src / "decision_ledger.jsonl").write_text("{}", encoding="utf-8")
    root = tmp_path / "backups"
    br.create_backup(user_dir=src, root=root)
    v = br.verify_backup(root)
    latest = root / v["path"].split("\\")[-1]
    (latest / "decision_ledger.jsonl").write_text("BOZUK", encoding="utf-8")
    v2 = br.verify_backup(root)
    assert v2["valid"] is False and "decision_ledger.jsonl" in v2["corrupt"]
    assert br.restore_test(root, tmp_path / "r")["ok"] is False


def test_audit_no_backup(tmp_path):
    a = br.audit(root=tmp_path / "yok")
    assert a["verdict"] == "NO-GO" and a["backup_exists"] is False
    assert a["live_allowed"] is False
