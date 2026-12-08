"""STRATEJİ KARAR DEFTERİ — Meta ::DEV28 + Gemini.

Her öneri/red kararının gerekçesi + ilgili kanıt (NET, HODL, risk,
regresyon, tazelik) TEK sayfada. Salt okunur toplama, emir YOK, NO-GO.
GO kanıtı DEĞİLDİR.
"""
from __future__ import annotations

from typing import Any

from ui import (
    data_freshness as fresh,
)
from ui import (
    decision_audit as da,
)
from ui import (
    regression_alerts as rga,
)
from ui import (
    risk_metrics as rm,
)


def entries(limit: int = 20) -> list[dict[str, Any]]:
    rows = da.recent(limit)
    # Kanıt anlık görüntüsü — her karara aynı snapshot eklenir (açıkça belirtilir).
    risk = rm.metrics()
    regression = rga.analyze()
    freshness = fresh.check()
    out = []
    for r in rows:
        out.append({
            "id": r.get("id"), "at": r.get("at"),
            "status": r.get("status", "NO-GO"),
            "reason": str(r.get("reason_code", ""))[:240],
            "net": r.get("net"), "hodl": r.get("hodl_net"),
            "fingerprint": r.get("fingerprint"), "device": r.get("device"),
            "risk_flags": [f for f in risk.get("risk_flags", []) if f],
            "regression": [a.get("code") for a in regression.get("alerts", [])],
            "freshness": freshness.get("evidence"),
            "evidence_note": "kanıtlar defter okunurken anlık alındı",
        })
    return out


def journal(limit: int = 20) -> dict[str, Any]:
    items = entries(limit)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "count": len(items), "entries": items,
            "reason": "karar defteri kanıt toplar, GO kanıtı değildir"}


def audit() -> dict[str, Any]:
    j = journal(5)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "entries": j["count"], "live_allowed": False}
