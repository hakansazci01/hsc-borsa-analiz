"""META 31. PARTİ — kanıt paneli, grafik doğrulama, kilit açıklamaları, mobil.

1) Kanıt paneli eklentilerinin açıklaması + test.
2) Grafik doğrulama açıklaması + doğru veri kanıtı.
3) İzleme kilit açıklaması + 0 emir kanıtı.
4) Tüm kart ve grafikler mobilde sade.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "kanit": "Her eklentinin çalışıyor kanıtını tek sayfada gösterir.",
    "grafik": "Grafiklerin doğru veriyi çizdiğini doğrular.",
    "kilit": "İzleme modunda 0 emir ve canlı kapalı olduğunu kanıtlar.",
}
CHART_DATA = {"hodl": (-0.216, -18.162), "fee": (0.10, 0.075)}


def evidence_desc(results: Any) -> dict[str, Any]:
    if not isinstance(results, dict) or not results:
        return {"ok": False, "works": False, "reason": "kanit:veri_yok", "live_allowed": False}
    described = all(str(k).strip() for k in results)
    return {"ok": True, "description": DESCRIPTIONS["kanit"],
            "plugins": len(results), "works": bool(described and all(results.values())),
            "live_allowed": False}


def chart_desc(charts: Any) -> dict[str, Any]:
    if not isinstance(charts, dict):
        return {"ok": False, "correct": False, "reason": "grafik:veri_yok", "live_allowed": False}
    bad = [k for k, v in CHART_DATA.items() if charts.get(k) != v]
    return {"ok": True, "description": DESCRIPTIONS["grafik"],
            "correct": not bad, "bad": bad, "live_allowed": False}


def lock_desc(orders: Any, live: Any) -> dict[str, Any]:
    try:
        o = int(orders)
    except (TypeError, ValueError):
        return {"ok": False, "works": False, "reason": "kilit:veri_yok", "live_allowed": False}
    works = bool(o == 0 and live is False)
    return {"ok": True, "description": DESCRIPTIONS["kilit"], "orders": o,
            "works": works, "live_allowed": False}


def mobile_sade(items: Any) -> dict[str, Any]:
    if not isinstance(items, (list, tuple)):
        return {"ok": False, "sade": False, "reason": "mobil:veri_yok", "live_allowed": False}
    return {"ok": True, "items": len(items), "sade": bool(0 < len(items) <= 12),
            "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
