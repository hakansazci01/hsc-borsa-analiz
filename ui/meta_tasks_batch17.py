"""META 17. PARTİ — misafir giriş, grafik, birleştirme, rozet, gezinme.

1) Misafir olarak devam: giriş opsiyonel, salt okunur erişim.
2) HODL grafiği veri doğrulaması.
3) Tüm eklentilerin tek ekranda çalıştığı birleştirme testi verisi.
4) İzleme uyarı rozeti (fee/spread).
5) 27 sayfa gezinme kanıtı.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, misafir WRITE YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def guest_access(user: Any = None, password: Any = None, guest: bool = True) -> dict[str, Any]:
    if guest:
        return {"ok": True, "mode": "MISAFIR", "read_only": True,
                "can_write": False, "orders": 0, "live_allowed": False}
    if user and password:
        return {"ok": True, "mode": "KULLANICI", "read_only": False,
                "can_write": True, "orders": 0, "live_allowed": False}
    return {"ok": False, "mode": "RED", "read_only": True,
            "can_write": False, "orders": 0, "live_allowed": False}


def hodl_chart_data(series: Any) -> dict[str, Any]:
    if not isinstance(series, dict):
        return {"ok": False, "points": 0, "reason": "chart:veri_yok",
                "live_allowed": False}
    clean = {}
    for key, value in series.items():
        v = _finite(value)
        if v is not None:
            clean[str(key)] = round(v, 6)
    if len(clean) < 2:
        return {"ok": False, "points": len(clean), "reason": "chart:yetersiz_veri",
                "live_allowed": False}
    return {"ok": True, "points": len(clean), "series": clean,
            "correct_order": ("Grid NET" in clean and "HODL" in clean),
            "live_allowed": False}


def integration_check(modules_ok: Any, pages_ok: Any, gateway_ok: Any) -> dict[str, Any]:
    if not isinstance(modules_ok, int) or not isinstance(pages_ok, int):
        return {"ok": False, "integrated": False, "reason": "integration:veri_yok",
                "live_allowed": False}
    integrated = bool(modules_ok >= 10 and pages_ok >= 27 and gateway_ok is True)
    return {"ok": True, "modules": modules_ok, "pages": pages_ok,
            "integrated": integrated, "live_allowed": False}


def alert_badges(fee_pct: Any, spread_pct: Any,
                 fee_max: float = 0.15, spread_max: float = 0.10) -> dict[str, Any]:
    fee, spread = _finite(fee_pct), _finite(spread_pct)
    if fee is None or spread is None or fee < 0 or spread < 0:
        return {"ok": False, "badges": [], "reason": "badge:veri_yok",
                "live_allowed": False}
    badges = []
    if fee > fee_max:
        badges.append("FEE_YUKSEK")
    if spread > spread_max:
        badges.append("SPREAD_YUKSEK")
    return {"ok": True, "badges": badges, "alert": bool(badges),
            "fee_pct": fee, "spread_pct": spread, "live_allowed": False}


def navigation_proof(links: Any, pages: Any) -> dict[str, Any]:
    if not isinstance(links, (list, tuple)) or not isinstance(pages, (list, tuple)):
        return {"ok": False, "all_ok": False, "reason": "nav:veri_yok",
                "live_allowed": False}
    missing = sorted(set(pages) - set(links))
    return {"ok": True, "links": len(links), "pages": len(pages),
            "missing": missing, "all_ok": not missing and len(pages) >= 27,
            "live_allowed": False}
