"""::DEV156 — denetim günlüğü süreçler arası kilitli ve idempotent."""
from __future__ import annotations

import contextlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ui import audit_log, auth

ROOT = Path(__file__).resolve().parent.parent
USER = "qa_audit_lock"


def test_audit_append_is_idempotent_and_concurrent_safe():
    with contextlib.suppress(Exception):
        auth.register(USER, "AuditLock123")
    path = audit_log._path(USER)
    if path.exists():
        path.unlink()
    lock = path.parent / "hsc_audit.lock"
    if lock.exists():
        lock.unlink()
    try:
        first = audit_log.append(USER, "TEST", {"idempotency_key": "x1"})
        again = audit_log.append(USER, "TEST", {"idempotency_key": "x1"})
        assert first is True and again is False

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(
                lambda i: audit_log.append(USER, "TEST",
                                           {"idempotency_key": f"k{i}"}),
                range(20)))
        rows = list(audit_log.recent(USER, 100))
        keys = {r.get("idempotency_key") for r in rows}
        assert {f"k{i}" for i in range(20)} <= keys
    finally:
        with contextlib.suppress(Exception):
            auth.delete_account(USER)


def test_cross_lock_is_fail_closed():
    src = (ROOT / "ui" / "audit_log.py").read_text(encoding="utf-8")
    assert "def _cross_lock(" in src
    assert "os.O_CREAT | os.O_EXCL" in src
    assert 'raise RuntimeError("audit_log: yazma kilidi alınamadı")' in src
