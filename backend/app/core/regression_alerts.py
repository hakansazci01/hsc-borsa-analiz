# -*- coding: utf-8 -*-
"""Regresyon alarmı salt-okunur görünümü (Meta ::DEV24). NO-GO."""
from __future__ import annotations

from typing import Any

from backend.app.core.decision_audit import snapshot
from backend.app.core.risk_metrics import metrics
from backend.app.core.param_versions import versions


def analyze(limit: int = 200) -> dict[str, Any]:
    rows = snapshot(limit).get("decisions", [])
    half = len(rows) // 2
    newer, older = rows[:half], rows[half:]

    def nets(rs: list[dict[str, Any]]) -> list[float]:
        return [float(r["net"]) for r in rs
                if isinstance(r.get("net"), (int, float))]

    new_nets, old_nets = nets(newer), nets(older)
    nn = sum(new_nets) / len(new_nets) if new_nets else None
    on = sum(old_nets) / len(old_nets) if old_nets else None
    dd = float(metrics(limit).get("max_drawdown") or 0)
    ver = versions(1)
    version = int(ver[0].get("version", 0)) if ver else 0
    rollback = version - 1 if version >= 2 else None

    alerts: list[dict[str, Any]] = []
    if nn is not None and on is not None and nn < on * 0.8:
        alerts.append({"code": "net_regresyon",
                       "message": f"NET kötüleşti: {round(on, 2)} → {round(nn, 2)}"})
    if dd > 50:
        alerts.append({"code": "drawdown_kotilesme",
                       "message": f"Max drawdown ₺{dd}"})
    for a in alerts:
        a.update({"rollback_suggestion": f"v{rollback}" if rollback else "yok",
                  "applied": False, "live_allowed": False})
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "current_version": version, "alerts": alerts,
            "has_alert": bool(alerts), "applied_any": False}
