"""HESAP SEVİYESİ GÜNLÜK DRAWDOWN CAP + BİLDİRİM FAN-OUT — P0.

Günlük kayıp eşiği aşılınca tüm stratejileri durdurur ve kayıtlı
bildirim kanallarına (callback) fan-out yapar. Emir göndermez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

import time
from typing import Any, Callable

_listeners: list[Callable[[dict[str, Any]], None]] = []


def register_listener(fn: Callable[[dict[str, Any]], None]) -> None:
    if fn not in _listeners:
        _listeners.append(fn)


def unregister_listener(fn: Callable[[dict[str, Any]], None]) -> None:
    try:
        _listeners.remove(fn)
    except ValueError:
        pass


def _fanout(event: dict[str, Any]) -> int:
    n = 0
    for fn in list(_listeners):
        try:
            fn(event)
            n += 1
        except Exception:
            continue
    return n


def check(daily_pnl: float, cap: float, *, equity: float = 0.0) -> dict[str, Any]:
    """Günlük PnL cap'i aşıldı mı?"""
    try:
        pnl = float(daily_pnl); c = float(cap)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "veri_yok", "breached": False, "live_allowed": False}
    if c <= 0:
        return {"ok": False, "reason": "cap_pozitif_olmali", "breached": False, "live_allowed": False}
    breached = pnl <= -abs(c)
    pct = (pnl / equity * 100.0) if equity and equity != 0 else None
    event = {"type": "daily_drawdown_cap", "daily_pnl": round(pnl, 6),
             "cap": c, "breached": breached, "pnl_pct_of_equity": (
                 round(pct, 4) if pct is not None else None),
             "action": ("halt_all_strategies" if breached else "continue"),
             "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    notified = 0
    if breached:
        notified = _fanout(event)
    return {"ok": True, "breached": breached, "daily_pnl": round(pnl, 6),
            "cap": c, "action": event["action"], "notified_listeners": notified,
            "live_allowed": False, "go": False}


def reset_daily() -> dict[str, Any]:
    return {"ok": True, "reset": True, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "live_allowed": False, "go": False}


__all__ = ["register_listener", "unregister_listener", "check", "reset_daily"]
