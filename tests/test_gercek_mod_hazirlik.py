# -*- coding: utf-8 -*-
"""::DEV186 — Hazırlık analizi okur, gerçek modu açmaz."""
from __future__ import annotations

from ui import gercek_mod_hazirlik as h


def test_snapshot_is_no_go_and_never_ready_without_evidence():
    s = h.snapshot()
    assert s["ok"] is True and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False and s["go"] is False
    assert s["total"] >= 5 and len(s["checks"]) == s["total"]
    assert "Maliyet sonrası kanıt var" in [r["kontrol"] for r in s["checks"]]


def test_report_is_plain_and_mentions_no_order():
    text = h.report()
    assert "NO-GO" in text and "AÇMAZ" in text
    assert "komisyon" in text.lower() and "onay" in text.lower()
