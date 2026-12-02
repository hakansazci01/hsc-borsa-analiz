# -*- coding: utf-8 -*-
"""Denetim raporu salt-okunur görünümü (Meta ::DEV29)."""
from __future__ import annotations

import hashlib
import html
from typing import Any

from backend.app.core.data_freshness import snapshot as freshness
from backend.app.core.decision_audit import snapshot as decisions
from backend.app.core.regression_alerts import analyze
from backend.app.core.risk_metrics import metrics


def build(limit: int = 100) -> dict[str, Any]:
    rows = decisions(limit).get("decisions", [])
    risk = metrics(limit)
    regression = analyze(limit)
    fresh = freshness()
    body = "<!doctype html><html lang='tr'><head><meta charset='utf-8'><title>HSC Denetim Raporu</title></head><body>"
    body += "<h1>HSC Denetim Raporu — NO-GO</h1>"
    body += f"<p>Risk: max drawdown ₺{html.escape(str(risk.get('max_drawdown')))}</p>"
    body += f"<p>Regresyon: {html.escape(str([a.get('code') for a in regression.get('alerts', [])]))}</p>"
    body += f"<p>Tazelik: {html.escape(str(fresh.get('evidence')))}</p>"
    body += "<table border='1'><tr><th>Zaman</th><th>Karar</th><th>Gerekçe</th><th>NET</th></tr>"
    for r in rows:
        body += "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            html.escape(str(r.get("at", ""))), html.escape(str(r.get("status", ""))),
            html.escape(str(r.get("reason_code", ""))[:160]), html.escape(str(r.get("net", ""))))
    body += "</table><p>Kanıttır, GO kanıtı değildir. Canlı emir YOK.</p></body></html>"
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "html": body, "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]}
