"""BİRLEŞTİRME SONRASI GÜVEN/KATILIM — 5 panel nasıl karşılanıyor?

Meta ::HATIRLAT74: birleştirme bakım ve ölçekte tuttu; güven ve katılımda da
tutmalı. Mevcut trust/engagement kayıtlarını panellere eşler.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import control_merge as cm
from ui import engagement as eg
from ui import trust_measurement as tm

PANEL_MEMBERS = {
    g["merged_name"]: g["members"] for g in cm.candidates()["groups"]
}


def panel_mapping() -> dict[str, Any]:
    return {"ok": True, "panels": PANEL_MEMBERS, "count": len(PANEL_MEMBERS),
            "live_allowed": False}


def measure() -> dict[str, Any]:
    trust = tm.read()
    views = eg.read_views()
    rows = []
    for panel, members in PANEL_MEMBERS.items():
        t_vals = []
        for r in trust:
            if any(m in str(r.get("control", "")) for m in members):
                try:
                    t_vals.append(int(r.get("score", 0)))
                except (TypeError, ValueError):
                    continue
        v_count = sum(1 for r in views
                      if any(m in str(r.get("control", "")) for m in members))
        rows.append({"panel": panel,
                     "trust_mean": round(sum(t_vals) / len(t_vals), 3) if t_vals else None,
                     "trust_n": len(t_vals), "views": v_count})
    rows.sort(key=lambda r: (r["views"] or 0), reverse=True)
    rated = [r for r in rows if r["trust_mean"] is not None]
    return {"ok": True, "panels": len(rows), "rows": rows,
            "most_viewed": rows[0]["panel"] if rows else None,
            "most_trusted": max(rated, key=lambda r: r["trust_mean"])["panel"]
                            if rated else None,
            "data_available": bool(rated or views),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "panels": m["panels"], "data_available": m["data_available"],
            "most_viewed": m["most_viewed"], "most_trusted": m["most_trusted"],
            "reason": ("panel bazlı güven/katılım ölçümü arayüz iyileştirir; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
