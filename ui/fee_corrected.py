"""DÜZELTİLMİŞ MALİYET MODELİ — Meta 12. parti (resmi Binance fee verisi).

GOREV1: maker %0,09 varsayımı -> %0,10 (resmi Binance regular spot).
GOREV2: düzeltilmiş maliyetle backtest net'i.
GOREV3: BNB indirimli %0,075 senaryosu ayrı ve yan yana.
GOREV4: maliyet varsayımı değişirse otomatik uyarı.
GOREV5: v1.2 madde 1 — doğrulanmış maliyet + test.

Kaynak: Binance resmi fee sayfası (Kasım 2026), web araması.
HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

OFFICIAL_MAKER_PCT = 0.10   # resmi Binance Regular spot maker (BNB'siz)
OFFICIAL_TAKER_PCT = 0.10   # resmi Binance Regular spot taker
BNB_MAKER_PCT = 0.075       # BNB ile %25 indirim
OLD_ASSUMED_MAKER_PCT = 0.09  # önceki iyimser varsayım
SPREAD_PCT = 0.10
SLIPPAGE_PCT = 0.10


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def corrected_cost(bnb_discount: bool = False) -> dict[str, Any]:
    maker = BNB_MAKER_PCT if bnb_discount else OFFICIAL_MAKER_PCT
    taker = maker
    round_trip = round(2.0 * taker + SPREAD_PCT + 2.0 * SLIPPAGE_PCT, 6)
    return {"maker_pct": maker, "taker_pct": taker,
            "round_trip_pct": round_trip, "bnb_discount": bool(bnb_discount),
            "live_allowed": False}


def scenario_compare() -> dict[str, Any]:
    normal, bnb = corrected_cost(False), corrected_cost(True)
    return {
        "ok": True,
        "normal": {"maker_pct": normal["maker_pct"],
                   "round_trip_pct": normal["round_trip_pct"]},
        "bnb": {"maker_pct": bnb["maker_pct"],
                "round_trip_pct": bnb["round_trip_pct"]},
        "saving_pct": round(normal["round_trip_pct"] - bnb["round_trip_pct"], 6),
        "live_allowed": False,
    }


def corrected_net(trades_pct: Any, bnb_discount: bool = False) -> dict[str, Any]:
    values = []
    if isinstance(trades_pct, (list, tuple)):
        values = [_finite(x) for x in trades_pct]
        values = [x for x in values if x is not None]
    cost = corrected_cost(bnb_discount)["round_trip_pct"]
    net = round(sum(values) / len(values), 6) if values else None
    net_after = round(net - cost, 6) if net is not None else None
    return {"ok": net_after is not None, "trades": len(values),
            "gross_avg_pct": net, "round_trip_cost_pct": cost,
            "net_after_cost_pct": net_after,
            "verdict": "NO-GO" if (net_after is None or net_after <= 0) else "GO-ADAYI",
            "live_allowed": False}


def fee_assumption_guard(assumed_maker_pct: Any) -> dict[str, Any]:
    value = _finite(assumed_maker_pct)
    if value is None:
        return {"ok": False, "alert": True, "reason": "fee:varsayim_yok",
                "live_allowed": False}
    mismatch = abs(value - OFFICIAL_MAKER_PCT) > 1e-9
    return {
        "ok": not mismatch, "alert": mismatch,
        "assumed_pct": value, "official_pct": OFFICIAL_MAKER_PCT,
        "reason": f"fee:varsayim_{value}%_resmi_{OFFICIAL_MAKER_PCT}%" if mismatch else "",
        "live_allowed": False,
    }
