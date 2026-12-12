"""GELİŞMİŞ EMİR TİPLERİ — post-only, reduce-only, chase (P0).

Rakip platformlarda (3Commas, Bitsgap, HaasOnline) olan post-only/reduce-only/
chase (price-chasing) emir semantikleri. Bu modül yalnızca DOĞRULAMA ve PLAN
üretir: emir göndermez, kapıyı açmaz.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

from typing import Any

POST_ONLY = "post_only"
REDUCE_ONLY = "reduce_only"
CHASE = "chase"


def validate_flags(*, post_only: bool = False, reduce_only: bool = False,
                   chase: bool = False, side: str = "BUY",
                   qty: float = 0.0, position_qty: float = 0.0) -> dict[str, Any]:
    """Emir bayraklarının tutarlılığını doğrula."""
    side_u = str(side or "").upper()
    if side_u not in ("BUY", "SELL"):
        return {"ok": False, "reason": "gecersiz_side", "live_allowed": False}
    if post_only and reduce_only:
        return {"ok": False, "reason": "post_only_ve_reduce_only_cakisma",
                "live_allowed": False}
    if reduce_only:
        # reduce-only: emir pozisyonu azaltmalı; qty > position → red
        if qty <= 0:
            return {"ok": False, "reason": "qty_pozitif_olmali", "live_allowed": False}
        if position_qty == 0:
            return {"ok": False, "reason": "pozisyon_yok_reduce_only",
                    "live_allowed": False}
        if side_u == "SELL" and qty > position_qty:
            return {"ok": False, "reason": "reduce_only_qty_asimi", "live_allowed": False}
        if side_u == "BUY" and qty > abs(position_qty) and position_qty < 0:
            return {"ok": False, "reason": "reduce_only_qty_asimi", "live_allowed": False}
    return {"ok": True, "flags": {"post_only": bool(post_only),
            "reduce_only": bool(reduce_only), "chase": bool(chase)},
            "side": side_u, "live_allowed": False, "go": False}


def chase_price(bid: float, ask: float, side: str, *, offset_bps: float = 0.0) -> dict[str, Any]:
    """Chase: maker tarafında fiyat iyileştirme planı (fiyat önerisi, emir yok)."""
    try:
        b, a = float(bid), float(ask)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "fiyat_yok", "live_allowed": False}
    if b <= 0 or a <= 0 or b >= a:
        return {"ok": False, "reason": "gecersiz_book", "live_allowed": False}
    off = float(offset_bps) / 10000.0
    side_u = str(side or "").upper()
    if side_u == "BUY":
        # maker buy: bid'i bir tick yukarı çek (ask'ın altında kal)
        price = b + (a - b) * 0.5 + b * off
        price = min(price, a - (a - b) * 0.01)
    elif side_u == "SELL":
        price = a - (a - b) * 0.5 - a * off
        price = max(price, b + (a - b) * 0.01)
    else:
        return {"ok": False, "reason": "gecersiz_side", "live_allowed": False}
    return {"ok": True, "side": side_u, "price": round(price, 8),
            "bid": b, "ask": a, "spread_bps": round((a / b - 1) * 10000, 4),
            "live_allowed": False, "go": False, "sent": False}


def post_only_check(price: float, bid: float, ask: float, side: str) -> dict[str, Any]:
    """Post-only emir borsada maker olarak kalır mı? (taker olursa red)."""
    try:
        p, b, a = float(price), float(bid), float(ask)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "fiyat_yok", "live_allowed": False}
    side_u = str(side or "").upper()
    if side_u == "BUY":
        ok = p < a  # buy post-only: fiyat ask'ın altında → maker
    elif side_u == "SELL":
        ok = p > b  # sell post-only: fiyat bid'in üstünde → maker
    else:
        return {"ok": False, "reason": "gecersiz_side", "live_allowed": False}
    return {"ok": ok, "reason": ("maker" if ok else "taker_olurdu_red"),
            "price": p, "live_allowed": False, "go": False}


__all__ = ["validate_flags", "chase_price", "post_only_check"]
