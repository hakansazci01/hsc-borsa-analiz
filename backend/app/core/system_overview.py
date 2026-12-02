# -*- coding: utf-8 -*-
"""TEK SAYFA SİSTEM ÖZETİ — Meta ::DEV41.

Sağlık + risk + son karar + regresyon tek salt-okunur payload'da.
Emir YOK, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

from backend.app.core.data_freshness import snapshot as freshness
from backend.app.core.decision_audit import snapshot as decisions
from backend.app.core.regression_alerts import analyze as regressions
from backend.app.core.risk_metrics import metrics as risk


def snapshot(limit: int = 20) -> dict[str, Any]:
    d = decisions(limit)
    rows = d.get("decisions", [])
    last = rows[0] if rows else {}
    r = risk(limit)
    rg = regressions(limit)
    fr = freshness()
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "health": {"ok": True, "status": "ok", "paper_only": True},
            "risk": {"max_drawdown": r.get("max_drawdown"),
                     "volatility": r.get("volatility")},
            "last_decision": {"at": last.get("at"), "status": last.get("status"),
                              "reason": str(last.get("reason_code", ""))[:160],
                              "net": last.get("net")},
            "regressions": [a.get("code") for a in rg.get("alerts", [])],
            "freshness": fr.get("evidence"),
            "decision_count": len(rows)}
