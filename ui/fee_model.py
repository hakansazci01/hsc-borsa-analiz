"""TEK MALİYET KAYNAĞI — komisyon/yay/kayma/fee tier (salt okunur, fail-closed).

Sorun: proje içinde maliyet sabitleri dağınıktı (``quant_lab.FEE=0.001``,
``economics.py`` maker 0.10 / taker 0.15, ``amm.py`` 0.15, config 0.0015).
Bu modül config.yaml ``risk`` bloğunu TEK doğru kaynak yapar ve tüm maliyet
hesaplarını buradan türetir. Hiçbir yere yazmaz, ağa çıkmaz, emir vermez.

P0-69: maker oranı config'ten okunur (``risk.maker_commission_pct``).
Varsayılan maker %0,10; config'te alan yoksa/0 ise eski davranış korunur
(maker = taker). Taker oranı ``risk.commission_pct`` olarak kalır.
"""

from __future__ import annotations

import math
from typing import Any

DEFAULTS = {"commission_pct": 0.0015, "maker_commission_pct": 0.0010,
            "spread_pct": 0.0010, "slippage_pct": 0.0010,
            "tax_pct": 0.0, "financing_pct": 0.0}
# P0-69: gerçek Binance TR maker oranı %0,10. Eski maker=taker davranışı
# yalnız ``maker_commission_pct == 0`` için korunur.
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
    raw_maker = risk.get("maker_commission_pct")
    if raw_maker is None:
        # alan yok (veya None): varsayılan gerçek maker oranı (0.0010)
        maker = values["maker_commission_pct"]
    else:
        parsed_maker = _finite(raw_maker)
        if parsed_maker is None:
            maker = taker * MAKER_FACTOR
        elif parsed_maker == 0.0:
            # maker=0 → eski davranış (maker = taker)
            maker = taker * MAKER_FACTOR
        else:
            maker = parsed_maker
    values["maker_commission_pct"] = round(maker, 8)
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


def basabas_fiyat(entry: float, execution: str = "taker",
                  settings: Any = None,
                  cost_pct: float | None = None) -> float:
    """P0-67 — maliyet dahil başabaş fiyat: entry × (1 + tur maliyet oranı).

    ``cost_pct`` verilmezse tur maliyeti ``cost_for(execution)`` üzerinden
    gelir (maker icra → maker turu, taker → taker turu). ``cost_pct=0`` ise
    eski davranış: seviye girişe eşittir. Geçersiz giriş → 0.0.
    """
    e = _finite(entry)
    if e is None or e <= 0:
        return 0.0
    if cost_pct is None:
        oran = cost_for(execution, settings)["round_trip_pct"]
    else:
        parsed = _finite(cost_pct)
        oran = parsed if parsed is not None else 0.0
    return round(float(e) * (1.0 + float(oran)), 8)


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
