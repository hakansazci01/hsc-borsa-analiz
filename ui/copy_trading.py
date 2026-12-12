"""COPY TRADING / SİNYAL PAYLAŞIMI — P2.

Takip edilen trader'ın sinyallerini kopyalama iskeleti. Emir göndermez;
sadece sinyal planı üretir ve risk limiti uygular.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

from typing import Any


def follow_signal(signal: dict[str, Any], *, scale: float = 1.0,
                 max_notional: float = 0.0) -> dict[str, Any]:
    try:
        qty = float(signal.get("qty", 0)) * float(scale)
        price = float(signal.get("price", 0))
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_sinyal", "live_allowed": False}
    if qty <= 0 or price <= 0:
        return {"ok": False, "reason": "pozitif_olmayan", "live_allowed": False}
    notional = qty * price
    if max_notional > 0 and notional > max_notional:
        scale2 = max_notional / notional
        qty = qty * scale2
        notional = qty * price
    return {"ok": True, "symbol": str(signal.get("symbol", "")).upper(),
            "side": str(signal.get("side", "")).upper(), "qty": round(qty, 8),
            "price": price, "notional": round(notional, 6), "scale": scale,
            "live_allowed": False, "go": False, "sent": False}


def leaderboard_entry(trader_id: str, metrics: dict[str, Any]) -> dict[str, Any]:
    return {"trader_id": str(trader_id), "metrics": dict(metrics or {}),
            "live_allowed": False, "go": False}


__all__ = ["follow_signal", "leaderboard_entry"]
