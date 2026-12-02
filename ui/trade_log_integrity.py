"""İŞLEM LOGU BÜTÜNLÜĞÜ — Meta GÖREV1 (salt okunur, fail-closed).

Kural: her işlem kaydında **maliyet**, **dolum fiyatı** ve **hata kodu** zorunlu.
Eksik alanlı kayıt teste DAHİL EDİLMEZ. Brüt kâr kabul edilmez; maliyet alanı
yoksa kayıt reddedilir.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK.
"""

from __future__ import annotations

import math
from typing import Any

REQUIRED = ("cost_pct", "fill_price", "error_code")
_COST_KEYS = ("cost_pct", "fee_pct", "cost_try", "fee_try")
_FILL_KEYS = ("fill_price", "fill", "avg_fill_price")


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _first_present(record: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in record and record[key] is not None:
            return record[key]
    return None


def validate_trade(record: Any) -> dict[str, Any]:
    """Tek kaydı doğrula — eksik maliyet/dolum/hata kodu varsa RED."""
    if not isinstance(record, dict):
        return {"ok": False, "missing": list(REQUIRED), "reason": "kayıt sözlük değil"}
    missing: list[str] = []
    cost = _finite(_first_present(record, _COST_KEYS))
    if cost is None or cost < 0:
        missing.append("cost_pct")
    fill = _finite(_first_present(record, _FILL_KEYS))
    if fill is None or fill <= 0:
        missing.append("fill_price")
    if "error_code" not in record or record["error_code"] is None:
        missing.append("error_code")
    return {
        "ok": not missing,
        "missing": missing,
        "cost_pct": cost,
        "fill_price": fill,
        "error_code": record.get("error_code"),
        "net_only": True,
    }


def filter_valid(trades: Any) -> dict[str, Any]:
    """Eksik loglu işlemleri testten çıkar; sayıları ve nedenleri döndür."""
    if not isinstance(trades, (list, tuple)):
        return {"valid": [], "rejected": [], "stats": {"total": 0, "valid": 0,
                "rejected": 0, "live_allowed": False}}
    checked = [(t, validate_trade(t)) for t in trades]
    valid = [t for t, c in checked if c["ok"]]
    rejected = [{"trade": t, "missing": c["missing"]}
                for t, c in checked if not c["ok"]]
    total = len(checked)
    return {
        "valid": valid,
        "rejected": rejected,
        "stats": {
            "total": total,
            "valid": len(valid),
            "rejected": len(rejected),
            "reject_rate_pct": round(100.0 * len(rejected) / total, 4) if total else 0.0,
            "live_allowed": False,
        },
    }


def net_after_cost(pct_or_try: Any, cost: Any) -> float | None:
    """Brüt getiriden maliyet düş — brüt asla net sayılmaz."""
    gross, c = _finite(pct_or_try), _finite(cost)
    if gross is None or c is None or c < 0:
        return None
    return round(gross - c, 8)
