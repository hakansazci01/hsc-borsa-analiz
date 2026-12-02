"""FIRSAT MALİYETİ / HODL KARŞILAŞTIRMASI — kar iddialarını ayıklar (salt okunur).

Meta AI Tur-7 önerisi: bir stratejinin fee-sonrası net getirisi, aynı dönemde
"sadece tut" (HODL) ve nakit/USD karşısında gösterilmeden KÂR sayılamaz.
Strateji tutmayı yenemiyorsa sonuç **NO-GO** — kullanıcı sahte +%0,3 ile
kandırılmaz.

HARD RULES: emir YOK, ağ YOK, yazma YOK. Brüt getiri kabul edilmez; strateji
getirisi maliyet düşülmüş olarak beklenir (``costs_applied`` doğrulanır).
"""

from __future__ import annotations

import math
from typing import Any, Sequence


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def hodl_return_pct(prices: Any) -> float | None:
    """Aynı dönemde sadece tut getirisi (ilk ve son geçerli fiyat)."""
    try:
        clean = [float(p) for p in (prices or []) if _finite(p) is not None]
    except (TypeError, ValueError):
        return None
    if len(clean) < 2 or clean[0] <= 0:
        return None
    return round((clean[-1] / clean[0] - 1.0) * 100.0, 6)


def compare(
    strategy_net_pct: Any,
    prices: Any,
    *,
    cash_pct: Any = 0.0,
    costs_applied: bool = False,
    fx_prices: Any = None,
) -> dict[str, Any]:
    """Strateji vs HODL vs nakit/USD — yenemiyorsa NO-GO."""
    net = _finite(strategy_net_pct)
    hodl = hodl_return_pct(prices)
    cash = _finite(cash_pct)
    if cash is None:
        cash = 0.0
    fx = hodl_return_pct(fx_prices) if fx_prices is not None else None
    if net is None or hodl is None:
        return {
            "ok": False, "reason": "veri yok/fiilsiz",
            "strategy_net_pct": net, "hodl_pct": hodl,
            "beats_hodl": False, "verdict": "NO-GO", "live_allowed": False,
        }
    diff = round(net - hodl, 6)
    cash_diff = round(net - cash, 6)
    beats = bool(net > hodl and net > cash)
    ok = bool(costs_applied and beats and net > 0)
    reasons: list[str] = []
    if not costs_applied:
        reasons.append("maliyetler uygulanmadi")
    if net <= 0:
        reasons.append("net <= 0")
    if net <= hodl:
        reasons.append("HODL yenilemedi")
    if net <= cash:
        reasons.append("nakit/USD yenilemedi")
    return {
        "ok": ok,
        "strategy_net_pct": net,
        "hodl_pct": hodl,
        "cash_pct": cash,
        "fx_pct": fx,
        "excess_vs_hodl_pct": diff,
        "excess_vs_cash_pct": cash_diff,
        "beats_hodl": bool(net > hodl),
        "costs_applied": bool(costs_applied),
        "verdict": "GO-ADAYI" if ok else "NO-GO",
        "reasons": reasons,
        "note": "GO-ADAYI değil: DSR/PBO/walk-forward kapıları ayrıca zorunlu",
        "live_allowed": False,
    }


def from_frame(
    strategy_net_pct: Any,
    frame: Any,
    *,
    costs_applied: bool = False,
    price_col: str = "Close",
    fx_series: Any = None,
) -> dict[str, Any]:
    """DataFrame'den HODL fiyat serisini çıkarıp karşılaştırır."""
    if frame is None or not hasattr(frame, "columns") or price_col not in frame.columns:
        return compare(strategy_net_pct, None, costs_applied=costs_applied)
    try:
        prices = frame[price_col].tolist()
    except Exception:
        prices = None
    return compare(strategy_net_pct, prices, costs_applied=costs_applied,
                   fx_prices=fx_series)
