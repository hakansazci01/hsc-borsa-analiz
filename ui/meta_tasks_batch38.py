"""META 38. PARTİ — audit/katalog/görsel/kilit açıklamaları (son tur).

1) Audit eklentisi açıklaması + rapor doğruluğu.
2) Katalog eklentilerinin açıklamaları güncelli + test.
3) Görsel tutarlılık açıklaması + aynı dil kanıtı.
4) Kilit testi açıklaması + 0 emir kanıtı.
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

DESCRIPTIONS = {
    "audit": "Denetim raporunun doğruluğunu ve eksiksizliğini kontrol eder.",
    "katalog": "Tüm eklentilerin açıklamasını ve çalışıyor kanıtını toplar.",
    "gorsel": "Tüm kartların aynı renk/yazı/düzen dilinde olduğunu kanıtlar.",
    "kilit": "İzleme modunda 0 emir ve canlı kapalı olduğunu gösterir.",
}


def audit_plugin(report: Any) -> dict[str, Any]:
    if not isinstance(report, dict) or not report:
        return {"ok": False, "correct": False, "reason": "audit:veri_yok", "live_allowed": False}
    required = ("plugins", "described", "works", "complete")
    missing = [k for k in required if k not in report]
    return {"ok": True, "description": DESCRIPTIONS["audit"],
            "missing": missing, "correct": not missing and bool(report.get("complete")),
            "live_allowed": False}


def catalog_updated(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        return {"ok": False, "all_described": False, "reason": "katalog:veri_yok",
                "live_allowed": False}
    missing = [k for k, v in entries.items() if not str(v).strip()]
    return {"ok": True, "description": DESCRIPTIONS["katalog"],
            "entries": len(entries), "missing": missing,
            "all_described": not missing, "live_allowed": False}


def visual_updated(cards: Any, style: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not cards:
        return {"ok": False, "consistent": False, "reason": "gorsel:veri_yok", "live_allowed": False}
    bad = [c for c in cards if c != style]
    return {"ok": True, "description": DESCRIPTIONS["gorsel"],
            "cards": len(cards), "inconsistent": bad, "consistent": not bad,
            "live_allowed": False}


def lock_plugin(orders: Any, live: Any) -> dict[str, Any]:
    try:
        o = int(orders)
    except (TypeError, ValueError):
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok", "live_allowed": False}
    return {"ok": True, "description": DESCRIPTIONS["kilit"], "orders": o,
            "live": live, "locked": bool(o == 0 and live is False), "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
