"""
Risk yonetimi: pozisyon boyutlandirma, stop-loss, take-profit hesaplamalari.
"""

from __future__ import annotations

import math


def position_size(
    capital: float,
    risk_pct: float,
    entry_price: float,
    stop_price: float,
) -> float:
    """
    Risk-e dayali pozisyon miktari hesapla.

    Kullanilacak sermaye = capital * risk_pct
    Iskelet risk = abs(entry - stop)
    Miktar = kullanilacak sermaye / iskelet risk

    Ek kisit: miktar * giris fiyati asla disponibl sermayeyi asamaz
    (kovanin global risk botu gibi).
    """
    if capital <= 0 or risk_pct <= 0 or entry_price <= 0 or stop_price <= 0:
        return 0.0
    risk_amount = capital * risk_pct
    per_share_risk = abs(entry_price - stop_price)
    if per_share_risk <= 0:
        return 0.0
    qty = risk_amount / per_share_risk
    # Alim Gucu kilidi: qty * entry_price <= capital
    affordable = math.floor((capital / entry_price) * 100) / 100
    qty = min(qty, affordable)
    return math.floor(qty * 100) / 100  # 2 ondalik yuvarla


def fixed_fraction_size(
    capital: float,
    fraction: float,
    price: float,
) -> float:
    """
    Sabit oranli pozisyon boyutu (capital * fraction / price).

    fraction (0, 1] araliginda olmali; 0, negatif veya 1'den buyuk degerler
    anlamsiz/leverajli pozisyon uretir -> 0.0 doner.
    """
    if not 0 < fraction <= 1:
        return 0.0
    if capital <= 0 or price <= 0:
        return 0.0
    alloc = capital * fraction
    qty = alloc / price
    return math.floor(qty * 100) / 100


def stop_levels(
    entry_price: float,
    stop_loss_pct: float,
    take_profit_pct: float,
    direction: str = "long",
) -> tuple[float, float]:
    """
    Stop-loss ve take-profit fiyatlarini dondurur.

    direction: 'long'/'short' (buyuk/kucuk harf ve bosluklar normalize edilir).
    """
    direction = str(direction).strip().lower()
    if direction not in ("long", "short"):
        raise ValueError(f"gecersiz pozisyon yonu: {direction!r}")
    if direction == "long":
        sl = entry_price * (1 - stop_loss_pct)
        tp = entry_price * (1 + take_profit_pct)
    else:
        sl = entry_price * (1 + stop_loss_pct)
        tp = entry_price * (1 - take_profit_pct)
    return round(sl, 4), round(tp, 4)
