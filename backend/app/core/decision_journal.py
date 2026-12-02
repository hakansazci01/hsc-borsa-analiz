# -*- coding: utf-8 -*-
"""Karar defteri salt-okunur görünümü (Meta ::DEV28). NO-GO."""
from __future__ import annotations

from typing import Any

from backend.app.core.data_freshness import snapshot as freshness_snapshot
from backend.app.core.decision_audit import snapshot
from backend.app.core.regression_alerts import analyze
from backend.app.core.risk_metrics import metrics


def journal(limit: int = 20) -> dict[str, Any]:
    rows = snapshot(limit).get("decisions", [])
    risk_flags = []
    if metrics(limit).get("max_drawdown", 0) > 50:
        risk_flags.append("yuksek_drawdown")
    regressions = [a.get("code") for a in analyze(limit).get("alerts", [])]
    freshness = freshness_snapshot()
    entries = [{
        "id": r.get("id"), "at": r.get("at"), "status": r.get("status"),
        "reason": str(r.get("reason_code") or "")[:240],
        "net": r.get("net"), "fingerprint": r.get("fingerprint"),
        "risk_flags": risk_flags, "regression": regressions,
        "freshness": freshness.get("evidence"),
    } for r in rows]
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "count": len(entries), "entries": entries}
