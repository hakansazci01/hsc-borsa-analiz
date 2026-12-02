"""TEK MALİYET KAYNAĞI — komisyon/yay/kayma/fee tier (salt okunur, fail-closed).

Sorun: proje içinde maliyet sabitleri dağınıktı (``quant_lab.FEE=0.001``,
``economics.py`` maker 0.10 / taker 0.15, ``amm.py`` 0.15, config 0.0015).
Bu modül config.yaml ``risk`` bloğunu TEK doğru kaynak yapar ve tüm maliyet
hesaplarını buradan türetir. Hiçbir yere yazmaz, ağa çıkmaz, emir vermez.

Varsayılanlar mevcut davranışla birebir aynıdır (regresyon yok):
  commission (config), spread, slippage; maker = taker (resmi Binance spot,
  Meta 12. parti ile düzeltildi — eski ×0.6 varsayımı kaldırıldı).
"""

from __future__ import annotations

import math
from typing import Any

DEFAULTS = {"commission_pct": 0.0015, "spread_pct": 0.0010,
            "slippage_pct": 0.0010, "tax_pct": 0.0, "financing_pct": 0.0}
# Meta 12. parti: resmi Binance Regular spot maker=taker=%0,10. Eski 0.6 çarpanı
# (%0,09) doğrulanmadı; artık maker=taker (indirim sadece BNB/VIP ile).
MAKER_FACTOR = 1.0


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) and out >= 0 else None


def _section(cfg: Any, name: str) -> dict[str, Any]:
    if not isinstance(cfg, dict):
        return {}
    value = cfg.get(name)
    return value if isinstance(value, dict) else {}


def from_config(settings: Any = None) -> dict[str, float]:
    """Config risk bloğundan maliyet modeli — bozuk değerler varsayılan değil RED.

    Bozuk/negatif bir alan varsa o alan varsayılana DÜŞER ama ``valid=False``
    döner; çağıran fail-closed karar verebilir.
    """
    risk = _section(settings, "risk")
    values: dict[str, float] = {}
    valid = True
    for key, default in DEFAULTS.items():
        parsed = _finite(risk.get(key))
        if parsed is None:
            parsed = default
            if key in risk:  # alan var ama bozuksa sessizce varsayılana düşme
                valid = False
        values[key] = round(parsed, 8)
    taker = values["commission_pct"]
    values["maker_commission_pct"] = round(taker * MAKER_FACTOR, 8)
    # ::DEV183 — spread alış-satış farkıdır, GİDİŞ-DÖNÜŞTE BİR kez ödenir;
    # komisyon/kayma/vergi iki kez, finansman (varsa) bir kez ödenir.
    tax = values["tax_pct"]
    financing = values["financing_pct"]
    values["round_trip_taker_pct"] = round(
        2 * taker + values["spread_pct"] + 2 * values["slippage_pct"]
        + 2 * tax + financing, 8)
    values["round_trip_maker_pct"] = round(
        2 * values["maker_commission_pct"] + 2 * values["slippage_pct"]
        + 2 * tax + financing, 8)
    values["valid"] = 1.0 if valid else 0.0
    return values


def cost_for(execution: str = "taker", settings: Any = None) -> dict[str, float]:
    """Seçilen execution modu için etkin maliyet (maker taker'dan ucuz olmalı)."""
    model = from_config(settings)
    maker = str(execution or "taker").strip().lower() == "maker"
    commission = model["maker_commission_pct"] if maker else model["commission_pct"]
    return {
        "commission_pct": commission,
        "spread_pct": 0.0 if maker else model["spread_pct"],
        "slippage_pct": model["slippage_pct"],
        "tax_pct": model["tax_pct"],
        "financing_pct": model["financing_pct"],
        "round_trip_pct": (model["round_trip_maker_pct"] if maker
                           else model["round_trip_taker_pct"]),
        "valid": model["valid"],
    }


def gap_floor_pct(execution: str = "taker", settings: Any = None,
                  multiple: float = 4.0) -> float:
    """Grid aralığı tabanı — komisyonun ``multiple`` katı (varsayılan 4x)."""
    cost = cost_for(execution, settings)
    mult = _finite(multiple)
    if mult is None or mult <= 0:
        mult = 4.0
    return round(max(mult * cost["commission_pct"],
                     2.0 * cost["spread_pct"]), 8)


def net_try(notional: float, gross_pct: float, execution: str = "taker",
            settings: Any = None) -> float:
    """Brüt yüzde getiriden maliyet sonrası TL kâr (negatif olabilir)."""
    n, g = _finite(notional), _finite(gross_pct)
    if n is None or g is None:
        return 0.0
    cost = cost_for(execution, settings)
    # cost["round_trip_pct"] kesir (0.006 = %0,6); gross_pct yüzde (1.0 = %1).
    cost_points = cost["round_trip_pct"] * 100.0
    return round(n * (g - cost_points) / 100.0, 6)


def worth_it(notional: float, gross_pct: float, min_net_try: float = 0.30,
             execution: str = "taker", settings: Any = None) -> dict[str, Any]:
    """Minimum net TL eşiği kararı — brüt kâr asla yeterli sayılmaz."""
    net = net_try(notional, gross_pct, execution, settings)
    floor = _finite(min_net_try)
    floor = floor if floor is not None else 0.30
    return {
        "net_try": net, "min_net_try": floor,
        "ok": bool(net > floor),
        "live_allowed": False,
    }
