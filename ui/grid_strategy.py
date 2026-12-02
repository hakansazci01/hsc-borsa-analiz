"""F3.2/F3.4 — türetilmiş BTC_TRY spot grid kontratı (salt okunur, fail-closed).

HARD RULES: emir YOK, ağ YOK, secret YOK, config.yaml'a YAZMA YOK.

Kontrat; sermaye, borsa minimum emir tutarı ve gidiş-dönüş komisyondan
türetilir. Sabit sabitler kullanılmaz: her değer yapılandırmadan gelir.
Eksik/bozuk/herhangi bir girdi ``go=False`` üretir (fail-closed).
Martingale, sinyal-tek-başına-giriş, yasaklı parite, aralığı genişletme ve
katman çarpma hiçbir yoldan etkinleştirilemez.

Bu modül ``ui.strategy_mode`` tarafından kullanılır; kendi başına config
okumaz, yazmaz ve hiçbir yan etki oluşturmaz.
"""

from __future__ import annotations

import math
from typing import Any

SYMBOL = "BTC_TRY"
MAX_LAYERS_CAP = 5  # Meta AI ortak önerisi: 4-5 kademeli grid (eski cap 3)


def is_btc_try(symbol: Any) -> bool:
    """Yalnızca BTC_TRY kabul edilir (başka sembol grid fonksiyonuna girmez)."""
    return str(symbol or "").strip().upper() == SYMBOL


def assert_symbol(symbol: Any) -> None:
    """Grid fonksiyonlarına yasaklı sembol girişini açıkça reddet."""
    if not is_btc_try(symbol):
        raise ValueError("grid yalnızca BTC_TRY ile çalışır")


def _section(cfg: Any, name: str) -> dict[str, Any]:
    if not isinstance(cfg, dict):
        return {}
    value = cfg.get(name)
    return value if isinstance(value, dict) else {}


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _positive(value: Any, label: str, violations: list[str]) -> float | None:
    out = _finite(value)
    if out is None:
        violations.append(f"{label} missing/invalid")
        return None
    if out <= 0:
        violations.append(f"{label} <= 0")
        return None
    return out


def _integer(value: Any, label: str, violations: list[str]) -> int | None:
    out = _finite(value)
    if out is None or not out.is_integer():
        violations.append(f"{label} missing/invalid")
        return None
    return int(out)


def martingale_blocked(contract: dict[str, Any] | None) -> bool:
    """Kontrat geçersizse veya zararda büyütme açıksa ek katman YOK."""
    if not isinstance(contract, dict):
        return True
    return bool(not contract.get("go") or contract.get("martingale")
                or contract.get("signal_only_entry"))


def derive_contract(cfg: Any) -> dict[str, Any]:
    """Sermaye + minimum tutar + komisyondan grid kontratını türet.

    ``cfg`` zaten okunmuş config sözlüğüdür; bu fonksiyon dosyaya dokunmaz.
    Dönen tüm sayısal alanlar ya geçerli (sonlu, pozitif, minimum üstü) ya da
    ``go=False`` durumunda güvenli sıfırdır.
    """
    strategy = _section(cfg, "strategy")
    risk = _section(cfg, "risk")
    trading = _section(cfg, "trading")
    violations: list[str] = []

    pair = str(strategy.get("single_pair", "") or "").strip().upper()
    if pair != SYMBOL:
        violations.append("single_pair != BTC_TRY")

    commission = _positive(risk.get("commission_pct"), "commission_pct", violations)
    spread = _positive(risk.get("spread_pct"), "spread_pct", violations)
    multiplier = _positive(strategy.get("grid_gap_multiplier"),
                           "grid_gap_multiplier", violations)
    max_layers = _integer(strategy.get("max_grid_layers"),
                          "max_grid_layers", violations)
    if max_layers is not None and not (1 <= max_layers <= MAX_LAYERS_CAP):
        violations.append("max_grid_layers dışında (1..5 gerekli)")

    capital = _positive(trading.get("initial_capital_try"),
                        "initial_capital_try", violations)
    exposure = _positive(trading.get("max_exposure_pct"),
                         "max_exposure_pct", violations)
    if exposure is not None and exposure > 100:
        violations.append("max_exposure_pct > 100")
    min_ticket = _positive(trading.get("min_order_try"),
                           "min_order_try", violations)

    # Anahtar yoksa izin VAR sayılmaz — yasak kabul edilir (fail-closed).
    martingale_raw = strategy.get("martingale")
    signal_raw = strategy.get("signal_only_entry")
    if martingale_raw is None:
        violations.append("martingale missing (fail-closed)")
    if signal_raw is None:
        violations.append("signal_only_entry missing (fail-closed)")
    martingale = bool(martingale_raw)
    signal_only = bool(signal_raw)
    if martingale:
        violations.append("martingale=true")
    if signal_only:
        violations.append("signal_only_entry=true")

    gap = 0.0
    floor = 0.0
    round_trip = 0.0
    layers = 0
    layers_guess = 0
    budget = 0.0
    ticket = 0.0
    half_width = 0.0

    if not violations:
        # Gidiş-dönüş maliyeti = 2 × komisyon; taban = 4 × komisyon;
        # yay extra olarak 2 × spread kadar genişletilemez (alt sınır korunur).
        round_trip = 2.0 * float(commission)
        floor = 4.0 * float(commission)
        gap = max(float(multiplier) * round_trip, floor, 2.0 * float(spread))

        # Katman tahmini config'in üst sınırıdır; ASLA büyütülmez.
        layers_guess = int(max_layers)
        budget = float(capital) * (float(exposure) / 100.0)
        denom = float(min_ticket) * layers_guess
        layers = math.floor(budget / denom) if denom > 0 else 0
        layers = max(1, min(layers_guess, layers))
        ticket = math.floor((budget / layers) * 1e8) / 1e8
        half_width = gap * layers

        if not (gap > 0 and math.isfinite(gap)):
            violations.append("gap geçersiz")
        if not (1 <= layers <= layers_guess):
            violations.append("layers sınır dışı")
        if ticket < float(min_ticket) or not math.isfinite(ticket):
            violations.append("qty_per_layer < min_order_try")

    ok = not violations
    return {
        "go": ok,
        "single_pair": pair,
        "symbol": SYMBOL,
        "commission": round(float(commission) if commission is not None else 0.0, 8),
        "spread_pct": round(float(spread) if spread is not None else 0.0, 8),
        "multiplier": round(float(multiplier) if multiplier is not None else 0.0, 8),
        "round_trip_cost": round(round_trip, 8),
        "gap_pct": round(gap, 8),
        "gap_floor_pct": round(floor, 8),
        "capital_try": round(float(capital) if capital is not None else 0.0, 8),
        "exposure_pct": round(float(exposure) if exposure is not None else 0.0, 8),
        "budget_try": round(budget, 8),
        "min_order_try": round(float(min_ticket) if min_ticket is not None else 0.0, 8),
        "max_layers": int(max_layers) if max_layers is not None else 0,
        "layers_guess": layers_guess,
        "layers": layers,
        "qty_per_layer": ticket,
        "qty_per_layer_try": ticket,
        "range_half_pct": round(half_width, 8),
        "martingale": martingale,
        "martingale_disabled": not martingale,
        "signal_only_entry": signal_only,
        "auto_widen": False,
        "auto_multiply": False,
        "violations": violations,
        "reason": "; ".join(violations) if violations else "",
    }


def range_exit_rule(
    price: Any,
    anchor: Any,
    contract: dict[str, Any] | None = None,
    symbol: Any = SYMBOL,
) -> dict[str, Any]:
    """Fiyat türetilmiş aralıktan çıkarsa katman kapatma / yeni giriş yasağı.

    Aralık asla genişletilmez; katman sayısı asla çarpılmaz. ``contract``
    geçersizse, sembol BTC_TRY değilse veya fiyatlar okunamazsa fail-closed.
    """
    price_v = _finite(price)
    anchor_v = _finite(anchor)
    violations: list[str] = []
    if not is_btc_try(symbol):
        violations.append("single_pair != BTC_TRY")
    if price_v is None or price_v <= 0:
        violations.append("price missing/invalid")
    if anchor_v is None or anchor_v <= 0:
        violations.append("anchor missing/invalid")
    if not isinstance(contract, dict) or not contract.get("go"):
        violations.append("grid contract not valid")

    if violations:
        return {
            "go": False,
            "symbol": SYMBOL,
            "in_range": False,
            "new_layer_allowed": False,
            "close_all": True,
            "auto_widen": False,
            "auto_multiply": False,
            "lower": 0.0,
            "upper": 0.0,
            "gap_pct": 0.0,
            "layers": 0,
            "reason": "RANGE FAIL-CLOSED: " + "; ".join(violations),
            "violations": violations,
        }

    gap = _finite(contract.get("gap_pct"))
    layers = _finite(contract.get("layers"))
    if gap is None or gap <= 0 or layers is None or layers < 1:
        return {
            "go": False,
            "symbol": SYMBOL,
            "in_range": False,
            "new_layer_allowed": False,
            "close_all": True,
            "auto_widen": False,
            "auto_multiply": False,
            "lower": 0.0,
            "upper": 0.0,
            "gap_pct": 0.0,
            "layers": 0,
            "reason": "RANGE FAIL-CLOSED: gap/layers geçersiz",
            "violations": ["gap/layers geçersiz"],
        }

    # Yarı genişlik = gap × katman sayısı; türetilmiş değerin dışına asla çıkılmaz.
    half = gap * layers
    lower = anchor_v * (1.0 - half)
    upper = anchor_v * (1.0 + half)
    in_range = lower <= price_v <= upper
    allowed = bool(in_range and not martingale_blocked(contract))
    return {
        "go": in_range and allowed,
        "symbol": SYMBOL,
        "in_range": in_range,
        "new_layer_allowed": allowed,
        "close_all": not in_range,
        "auto_widen": False,
        "auto_multiply": False,
        "lower": round(lower, 8),
        "upper": round(upper, 8),
        "gap_pct": round(gap, 8),
        "layers": int(layers),
        "reason": "" if in_range else "RANGE EXIT: yeni katman YOK, mevcut katmanlar kural ile kapanır",
        "violations": [] if in_range else ["range exit"],
    }
