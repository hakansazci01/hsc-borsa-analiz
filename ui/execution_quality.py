"""EXECUTION QUALITY / TCA — gerçek dolum kalitesini ölçer, varsayımı otomatik değiştirmez.

Backtest'te sabit kayma varsayılır; canlıda post-only emirler kuyrukta bekler,
bazıları dolmaz, dolanlar ise çoğu zaman aleyhe hareket eder. Bu modül:

  * implementation shortfall (varış fiyatına göre gerçekleşen maliyet)
  * maker dolum oranı ve seviye bazlı dolum dağılımı
  * gözlenen kayma ile backtest varsayımı arasındaki fark
  * öneri üretir ama ASLA otomatik uygulamaz (kanıt kapısı ayrı)

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK. Küçük örneklemde
``reliable=False``; hiçbir çıktı maliyet varsayımını kendiliğinden değiştirmez.
"""

from __future__ import annotations

import math
from typing import Any

MIN_FILLS = 30


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def implementation_shortfall(arrival_price: Any, fill_price: Any, side: str = "buy") -> float | None:
    """Varış orta fiyatına göre gerçekleşen maliyet (yüzde, pozitif = kötü)."""
    arrival, fill = _finite(arrival_price), _finite(fill_price)
    if arrival is None or fill is None or arrival <= 0 or fill <= 0:
        return None
    direction = 1.0 if str(side).strip().lower().startswith("buy") else -1.0
    return round(direction * ((fill - arrival) / arrival) * 100.0, 6)


def summarize_fills(fills: Any) -> dict[str, Any]:
    """Dolum kayıtlarından TCA özeti. Her kayıt: arrival, fill, side, maker?, level?"""
    if not isinstance(fills, (list, tuple)) or not fills:
        return {"n": 0, "reliable": False, "shortfall_pct": None,
                "maker_fill_rate_pct": None, "live_allowed": False}
    shortfalls: list[float] = []
    submitted = 0
    maker_filled = 0
    by_level: dict[str, int] = {}
    for item in fills:
        if not isinstance(item, dict):
            continue
        submitted += 1
        value = implementation_shortfall(item.get("arrival"), item.get("fill"),
                                         str(item.get("side", "buy")))
        if value is not None:
            shortfalls.append(value)
        if item.get("maker") is True and item.get("fill") is not None:
            maker_filled += 1
        level = item.get("level")
        if level is not None:
            key = str(level)
            by_level[key] = by_level.get(key, 0) + 1
    n = len(shortfalls)
    mean = round(sum(shortfalls) / n, 6) if n else None
    worst = round(max(shortfalls), 6) if n else None
    maker_submitted = sum(1 for f in fills if isinstance(f, dict) and f.get("maker") is True)
    rate = round(100.0 * maker_filled / maker_submitted, 4) if maker_submitted else None
    return {
        "n": n,
        "reliable": bool(n >= MIN_FILLS),
        "shortfall_pct": mean,
        "worst_shortfall_pct": worst,
        "maker_fill_rate_pct": rate,
        "maker_submitted": maker_submitted,
        "by_level": by_level,
        "live_allowed": False,
    }


def compare_to_assumption(summary: dict[str, Any], assumed_slippage_pct: Any) -> dict[str, Any]:
    """Gözlenen kısayı backtest varsayımıyla karşılaştır — ÖNERİ, otomatik değişiklik YOK."""
    observed = summary.get("shortfall_pct")
    assumed = _finite(assumed_slippage_pct)
    if observed is None or assumed is None:
        return {"ok": False, "reason": "veri yok", "auto_applied": False,
                "live_allowed": False}
    gap = round(observed - assumed, 6)
    reliable = bool(summary.get("reliable"))
    suggestion = None
    if reliable and gap > 0.05:
        suggestion = "backtest kayma varsayımı düşük — kanıt defterine işlenmeli"
    elif reliable and gap < -0.05:
        suggestion = "backtest kayma varsayımı muhafazakâr — yine de elle onay gerekli"
    return {
        "ok": True, "observed_pct": observed, "assumed_pct": assumed,
        "gap_pct": gap, "reliable": reliable, "suggestion": suggestion,
        "auto_applied": False, "live_allowed": False,
        "note": "maliyet varsayımlarını yalnızca kanıt+insan onayı değiştirebilir",
    }
