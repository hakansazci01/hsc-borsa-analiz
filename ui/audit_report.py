"""SALT OKUNUR DENETİM RAPORU (HTML) — Meta ::DEV29 + Gemini.

Karar defteri + kanıtlar tek, taşınabilir HTML belgesinde. Tarayıcıdan
PDF olarak yazdırılabilir. Sunucu dosya YAZMAZ, emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import hashlib
import html
import time
from typing import Any

from ui import (
    data_freshness as fresh,
)
from ui import (
    decision_journal as djn,
)
from ui import (
    regression_alerts as rga,
)
from ui import (
    risk_metrics as rm,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else "—"), quote=True)


def build(limit: int = 100) -> dict[str, Any]:
    journal = djn.journal(limit)
    risk = rm.metrics()
    regression = rga.analyze()
    freshness = fresh.check()
    rows = []
    for e in journal.get("entries", []):
        rows.append(
            "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                _esc(e.get("at")), _esc(e.get("id")),
                _esc(e.get("status")), _esc(e.get("reason")),
                _esc(e.get("net")), _esc(e.get("fingerprint"))))
    parts = [
        "<!doctype html><html lang='tr'><head><meta charset='utf-8'>",
        "<title>HSC Denetim Raporu</title>",
        "<style>body{font-family:sans-serif;margin:2rem;color:#222}",
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:6px;font-size:12px}",
        "th{background:#eee}.no-go{color:#b00;font-weight:bold}</style></head><body>",
        "<h1>HSC Borsa Analiz — Denetim Raporu</h1>",
        "<p class='no-go'>KARAR: NO-GO · live_allowed: false</p>",
        (f"<p>Üretim: {_esc(time.strftime('%Y-%m-%dT%H:%M:%S'))} · "
        f"karar sayısı: {len(rows)}</p>"),
        "<h2>Kanıt Özeti</h2><ul>",
        (f"<li>Risk: max drawdown ₺{_esc(risk.get('max_drawdown'))} · "
        f"volatilite {_esc(risk.get('volatility'))}</li>"),
        f"<li>Regresyon alarmları: {_esc([a.get('code') for a in regression.get('alerts', [])])}</li>",
        (f"<li>Veri tazeliği: {_esc(freshness.get('evidence'))} · "
        f"yaş {_esc(freshness.get('age_sec'))} sn</li>"),
        "</ul><h2>Karar Defteri</h2>",
        ("<table><thead><tr><th>Zaman</th><th>ID</th><th>Durum</th>"
        "<th>Gerekçe</th><th>NET</th><th>Fingerprint</th></tr></thead><tbody>"),
        *rows,
        "</tbody></table>",
        "<p>Bu rapor kanıttır; GO kanıtı değildir. Canlı emir YOK.</p>",
        "</body></html>",
    ]
    body = "".join(parts)
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "html": body, "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
            "entries": len(rows)}


def audit() -> dict[str, Any]:
    r = build(10)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "sha256": r["sha256"], "live_allowed": False}
