"""BORSA-TARAFI KORUYUCU EMİR (exchange-side stop-loss) — P0.

Süreç çökse bile borsada duran stop-loss/take-profit emirleri pozisyonu
korur. Bu modül YALNIZCA plan + doğrulama üretir: emir göndermez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

from typing import Any


def plan(symbol: str, side: str, qty: float, entry_price: float,
         stop_price: float, take_profit: float | None = None) -> dict[str, Any]:
    """Koruyucu emir planı (stop-loss + opsiyonel take-profit)."""
    try:
        q = float(qty); ep = float(entry_price); sp = float(stop_price)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_parametre", "live_allowed": False}
    if q <= 0 or ep <= 0 or sp <= 0:
        return {"ok": False, "reason": "pozitif_olmayan", "live_allowed": False}
    side_u = str(side or "").upper()
    if side_u not in ("BUY", "SELL"):
        return {"ok": False, "reason": "gecersiz_side", "live_allowed": False}
    # stop yönü kontrolü
    if side_u == "BUY":  # long pozisyon → stop entry'nin altında
        if not (sp < ep):
            return {"ok": False, "reason": "stop_yonu_hatali_long", "live_allowed": False}
    else:  # short → stop entry'nin üstünde
        if not (sp > ep):
            return {"ok": False, "reason": "stop_yonu_hatali_short", "live_allowed": False}
    legs = [{"type": "STOP_LOSS", "trigger": sp, "qty": q, "side": "SELL" if side_u == "BUY" else "BUY"}]
    if take_profit is not None:
        try:
            tp = float(take_profit)
        except (TypeError, ValueError):
            return {"ok": False, "reason": "tp_gecersiz", "live_allowed": False}
        if tp <= 0:
            return {"ok": False, "reason": "tp_pozitif_olmali", "live_allowed": False}
        legs.append({"type": "TAKE_PROFIT", "trigger": tp, "qty": q,
                     "side": "SELL" if side_u == "BUY" else "BUY"})
    return {"ok": True, "symbol": str(symbol).upper(), "side": side_u,
            "qty": q, "entry_price": ep, "legs": legs,
            "exchange_side": True, "survives_crash": True,
            "live_allowed": False, "go": False, "sent": False}


def verify_on_exchange(protective_ids: list[str] | None,
                       open_order_ids: set[str] | None) -> dict[str, Any]:
    """Koruyucu emirlerin borsada hâlâ durduğunu doğrula (fail-closed)."""
    ids = [str(x) for x in (protective_ids or []) if x not in (None, "")]
    open_ids = {str(x) for x in (open_order_ids or set())}
    if not ids:
        return {"ok": False, "reason": "koruyucu_id_yok", "live_allowed": False}
    missing = [i for i in ids if i not in open_ids]
    if missing:
        return {"ok": False, "reason": "koruyucu_borsada_yok",
                "missing": missing, "live_allowed": False}
    return {"ok": True, "verified": len(ids), "live_allowed": False, "go": False}


__all__ = ["plan", "verify_on_exchange"]
