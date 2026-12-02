"""META 20. PARTİ — arama/filtre, fee tablosu, grafik tutarlılığı, bildirim, son akış.

1) Arama/filtre sadeleştirme ve çalışma kanıtı.
2) Fee karşılaştırma tablosu verisi.
3) Grafik renk/yazı tipi tutarlılığı.
4) İzleme uyarı bildirim paneli.
5) Son akış: giriş → panel → eklentiler → grafikler → izleme.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

CHART_COLOR = "#22c55e"
CHART_FONT = "Inter"


def search_filter(query: str, items: Any, filtre: str = "") -> dict[str, Any]:
    if not isinstance(items, (list, tuple)):
        return {"ok": False, "results": [], "reason": "search:veri_yok",
                "live_allowed": False}
    q = str(query or "").strip().lower()
    f = str(filtre or "").strip().lower()
    results = []
    for item in items:
        text = str(item).lower()
        if q and q not in text:
            continue
        if f and f not in text:
            continue
        results.append(item)
    return {"ok": True, "query": q, "filter": f, "results": results,
            "count": len(results), "live_allowed": False}


def fee_table() -> dict[str, Any]:
    rows = [
        {"senaryo": "Resmi (BNB'siz)", "maker_pct": 0.10, "round_trip_pct": 0.50,
         "net_pct": -0.216},
        {"senaryo": "BNB indirimli", "maker_pct": 0.075, "round_trip_pct": 0.45,
         "net_pct": -0.166},
    ]
    return {"ok": True, "rows": rows, "verdict": "NO-GO", "live_allowed": False}


def chart_consistency(charts: Any) -> dict[str, Any]:
    if not isinstance(charts, (list, tuple)) or not charts:
        return {"ok": False, "consistent": False, "reason": "chart:veri_yok",
                "live_allowed": False}
    bad = []
    for c in charts:
        if not isinstance(c, dict) or c.get("color") != CHART_COLOR or c.get("font") != CHART_FONT:
            bad.append(str(c.get("name", "?")) if isinstance(c, dict) else "?")
    return {"ok": True, "color": CHART_COLOR, "font": CHART_FONT,
            "charts": len(charts), "inconsistent": bad,
            "consistent": not bad, "live_allowed": False}


def alert_panel(alerts: Any) -> dict[str, Any]:
    if not isinstance(alerts, (list, tuple)):
        return {"ok": False, "shown": 0, "reason": "alert:veri_yok",
                "live_allowed": False}
    shown = [str(a) for a in alerts if str(a).strip()]
    return {"ok": True, "shown": len(shown), "messages": shown[:5],
            "silent": not shown, "live_allowed": False}


def final_flow(login: bool, panel: bool, plugins: bool, charts: bool, monitoring: bool) -> dict[str, Any]:
    steps = {"giris": login, "ana_panel": panel, "eklentiler": plugins,
             "grafikler": charts, "izleme": monitoring}
    return {"ok": True, "steps": steps, "all_ok": all(steps.values()),
            "live_opened": False, "live_allowed": False}
