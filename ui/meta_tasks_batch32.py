"""META 32. PARTİ — son denetim raporu, mobil, kilit, giriş.

1) 12 eklentinin açıklama + çalışıyor kanıtı tek sayfalık son denetim raporu.
2) Son mobil testi (kartlar + grafikler sade).
3) Son kilit testi (0 emir, canlı kapalı).
4) Son giriş testi (misafir + opsiyonel şifre).
5) Tüm eklentiler + geri dön.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

PLUGIN_COUNT = 12


def final_audit_report(entries: Any) -> dict[str, Any]:
    if not isinstance(entries, (list, tuple)) or not entries:
        return {"ok": False, "complete": False, "reason": "denetim:veri_yok",
                "live_allowed": False}
    described = sum(1 for e in entries if isinstance(e, dict) and str(e.get("desc", "")).strip())
    works = sum(1 for e in entries if isinstance(e, dict) and bool(e.get("works")))
    complete = bool(len(entries) == PLUGIN_COUNT and described == PLUGIN_COUNT and works == PLUGIN_COUNT)
    return {"ok": True, "plugins": len(entries), "described": described,
            "works": works, "complete": complete, "live_allowed": False}


def final_mobile(cards: Any, charts: Any) -> dict[str, Any]:
    if not isinstance(cards, (list, tuple)) or not isinstance(charts, (list, tuple)):
        return {"ok": False, "sade": False, "reason": "mobil:veri_yok", "live_allowed": False}
    return {"ok": True, "cards": len(cards), "charts": len(charts),
            "sade": bool(cards and charts), "live_allowed": False}


def final_lock(orders: Any, live: Any) -> dict[str, Any]:
    try:
        o = int(orders)
    except (TypeError, ValueError):
        return {"ok": False, "locked": False, "reason": "kilit:veri_yok", "live_allowed": False}
    return {"ok": True, "orders": o, "live": live, "locked": bool(o == 0 and live is False),
            "live_allowed": False}


def final_login(guest: bool, optional_password: bool) -> dict[str, Any]:
    ok = bool(guest or optional_password)
    return {"ok": True, "guest": bool(guest), "optional_password": bool(optional_password),
            "works": ok, "orders": 0, "live_allowed": False}


def all_plugins(checks: Any) -> dict[str, Any]:
    if not isinstance(checks, dict) or not checks:
        return {"ok": False, "all_work": False, "reason": "plugin:veri_yok", "live_allowed": False}
    return {"ok": True, "checks": checks, "all_work": all(bool(v) for v in checks.values()),
            "return_to_meta": True, "live_opened": False, "live_allowed": False}
