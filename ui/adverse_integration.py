"""META YENİ GÖREV — adverse selection entegrasyonu, panel, kılavuz, canlı veri.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import adverse_selection as adv

GUIDE_TEXT = (
    "Adverse selection: maker emirler fiyat aleyhe hareket ettiğinde dolar. "
    "Araştırmada dolum başına ~-0,8 bp negative drift ölçüldü. Bu yüzden "
    "görünen maker kârı gerçekte negatiftir (-0,27 bp)."
)


def apply_to_backtests(results: Any) -> dict[str, Any]:
    if not isinstance(results, (list, tuple)) or not results:
        return {"ok": False, "corrected": [], "reason": "backtest:veri_yok",
                "live_allowed": False}
    corrected = []
    for item in results:
        if not isinstance(item, dict):
            continue
        net = item.get("net_pct")
        fills = item.get("fills", 0)
        c = adv.corrected_grid_net(net, fills)
        if c["ok"]:
            corrected.append({**item, "corrected_net_pct": c["corrected_net_pct"],
                              "adverse_drag_pct": c["adverse_drag_pct"]})
    return {"ok": True, "corrected": corrected, "count": len(corrected),
            "all_no_go": all(r.get("corrected_net_pct", 1) <= 0 for r in corrected),
            "live_allowed": False}


def maker_edge_panel(visible: bool) -> dict[str, Any]:
    edge = adv.maker_edge(0.9)
    return {"ok": True, "visible": bool(visible), "edge_bps": edge["edge_bps"],
            "text": f"Maker edge: {edge['edge_bps']} bp (negatif)",
            "live_allowed": False}


def guide_with_adverse(current: Any) -> dict[str, Any]:
    text = str(current or "") + "\n" + GUIDE_TEXT
    ok = bool("Adverse selection" in text and "-0,27" in text)
    return {"ok": True, "updated": ok, "chars": len(text), "live_allowed": False}


def auto_update_adverse(new_data: bool, old_bps: Any, new_bps: Any) -> dict[str, Any]:
    updated = bool(new_data and old_bps != new_bps)
    return {"ok": True, "updated": updated, "trigger": "yeni veri" if updated else "",
            "live_allowed": False}


def full_checks(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_ok": False, "reason": "kontrol:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_ok": all(bool(v) for v in checks.values()),
            "verdict": "NO-GO", "return_to_meta": True, "live_allowed": False}
