"""META 29. PARTİ — katalog görünümü, kanıt paneli, grafik doğrulama, kilit.

1) Katalog açıklamaları ana panelde + test.
2) Tüm eklentilerin çalışıyor kanıtını tek sayfada gösteren panel.
3) Grafiklerin doğru veri gösterdiği doğrulama.
4) İzlemede 0 emir + canlı kapalı kilit.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

EXPECTED_CHARTS = {"hodl": (-0.216, -18.162), "fee": (0.10, 0.075)}


def catalog_display(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "shown": 0, "reason": "katalog:veri_yok",
                "live_allowed": False}
    described = [k for k, v in entries.items() if str(v).strip()]
    return {"ok": True, "shown": len(described), "entries": described,
            "all_described": len(described) == len(entries), "live_allowed": False}


def evidence_panel(results: Any) -> dict[str, Any]:
    if not isinstance(results, dict) or not results:
        return {"ok": False, "all_work": False, "reason": "kanit:veri_yok",
                "live_allowed": False}
    return {"ok": True, "plugins": len(results), "rows": results,
            "all_work": all(bool(v) for v in results.values()),
            "live_allowed": False}


def chart_validation(charts: Any) -> dict[str, Any]:
    if not isinstance(charts, dict) or not charts:
        return {"ok": False, "correct": False, "reason": "grafik:veri_yok",
                "live_allowed": False}
    bad = []
    for name, expected in EXPECTED_CHARTS.items():
        actual = charts.get(name)
        if actual != expected:
            bad.append(name)
    return {"ok": True, "charts": len(charts), "expected": EXPECTED_CHARTS,
            "bad": bad, "correct": not bad, "live_allowed": False}


def zero_order_lock(orders: Any, live_flag: Any) -> dict[str, Any]:
    try:
        o = int(orders)
    except (TypeError, ValueError):
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok",
                "live_allowed": False}
    locked = bool(o == 0 and live_flag is False)
    return {"ok": True, "orders": o, "live": live_flag, "locked": locked,
            "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok",
                "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
