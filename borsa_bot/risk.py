"""
Risk yonetimi: pozisyon boyutlandirma, stop-loss, take-profit hesaplamalari.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any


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


def boyutlandir(sinyal: Any, *, capital: float, risk_pct: float,
                stop_price: float | None = None,
                mevcut_qty: float | None = None,
                max_yas_sec: float | None = None,
                simdi: float | None = None,
                qty_korunur: bool = False) -> Any:
    """P0-19 — Zincirin RİSK adımı: sözleşmeyi doğrula, adedi TİPLİ döndür.

    Alışta risk-e dayalı ``position_size`` (giriş fiyatı zorunlu), satışta
    ``min(sinyal.qty, mevcut_qty)``. Dönen nesne yeniden doğrulanır: bu adım
    alan tipini bozarsa (ör. qty'yi string yaparsa) sonraki adım yakalar.
    Her ret denetime yazılır (``sozlesme_ihlali`` — istisna çağırana gider).

    ``qty_korunur=True``: üretim çağıranı adedi kendi step/tick/pozisyon
    kuralıyla hesaplamıştır — hat adedi DEĞİŞTİRMEZ, yalnız doğrular.
    """
    from ui import sinyal_sozlesmesi as ss

    try:
        return _boyutlandir(sinyal, capital=capital, risk_pct=risk_pct,
                            stop_price=stop_price, mevcut_qty=mevcut_qty,
                            max_yas_sec=max_yas_sec, simdi=simdi,
                            qty_korunur=qty_korunur)
    except ss.SozlesmeIhlali as exc:
        ss.denetime_yaz({**exc.as_dict(),
                         "symbol": str(getattr(sinyal, "symbol", "") or "")},
                        kaynak="risk.boyutlandir")
        raise


def _boyutlandir(sinyal: Any, *, capital: float, risk_pct: float,
                 stop_price: float | None,
                 mevcut_qty: float | None,
                 max_yas_sec: float | None,
                 simdi: float | None,
                 qty_korunur: bool = False) -> Any:
    """``boyutlandir`` gövdesi — tek doğrulama zinciri, sarma denetim dışında."""
    from ui import sinyal_sozlesmesi as ss

    temiz = ss.dogrula_ve_al(sinyal, max_yas_sec=max_yas_sec, simdi=simdi)
    if qty_korunur:
        # Adet çağırandan: yeniden boyutlandırma YOK; yalnız pozitiflik denetimi.
        if temiz.qty <= 0:
            raise ss.SozlesmeIhlali("qty", "risk_boyutu_sifir")
        return temiz
    if temiz.side is ss.Side.SELL:
        if mevcut_qty is None:
            raise ss.SozlesmeIhlali("qty", "satista_mevcut_qty_zorunlu")
        # Sözleşme: adet pozisyonu AŞAMAZ — sessizce kırpılmaz, RED edilir.
        qty = float(ss.dogrula_ve_al(temiz, mevcut_qty=mevcut_qty).qty)
    else:
        if temiz.price is None:
            raise ss.SozlesmeIhlali("price", "risk_icin_fiyat_zorunlu")
        if stop_price is None:
            raise ss.SozlesmeIhlali("price", "risk_icin_stop_zorunlu")
        qty = position_size(capital=float(capital), risk_pct=float(risk_pct),
                            entry_price=float(temiz.price),
                            stop_price=float(stop_price))
    if qty <= 0:
        raise ss.SozlesmeIhlali("qty", "risk_boyutu_sifir")
    yeni = replace(temiz, qty=qty, meta={**temiz.meta,
                                         "risk": {"capital": float(capital),
                                                  "risk_pct": float(risk_pct),
                                                  "stop_price": stop_price}})
    return ss.dogrula_ve_al(yeni, mevcut_qty=mevcut_qty, simdi=simdi)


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
