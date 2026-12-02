"""Otomatik tazeleme testleri — canlı YOK."""

from __future__ import annotations

import time

from ui import auto_refresh as ar


def test_signature_and_refresh():
    a = ar.bar_signature([100 + i for i in range(50)])
    b = ar.bar_signature([100 + i for i in range(51)])
    assert a["ok"] is True and b["ok"] is True
    assert a["signature"] != b["signature"]
    ch = ar.should_refresh(a, b)
    assert ch["ok"] is True and ch["changed"] is True
    assert ar.should_refresh(a, a)["changed"] is False
    assert ar.should_refresh(None, a)["ok"] is False


def test_freshness_and_audit():
    cur = ar.bar_signature([100 + i for i in range(50)])
    old = dict(cur)
    old["ts"] = time.time() - 1000
    f = ar.freshness(old, cur, max_age_sec=2000)
    assert f["ok"] is True and f["stale"] is False
    stale = ar.freshness(old, dict(cur, signature="51:200.0"))
    assert stale["stale"] is True and stale["status"] == "TAZELENMELİ"
    a = ar.audit(old, cur)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
