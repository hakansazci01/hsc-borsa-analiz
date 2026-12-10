"""İCRA ALGORİTMALARI (SALT PLAN) — TWAP ve iceberg dilimleme.

Büyük bir emri küçük parçalara bölmek piyasa etkisini ve kaymayı azaltır;
kurumsal masalar TWAP/VWAP/POV/iceberg kullanır (2026 araştırması). Bu modül
YALNIZCA plan üretir: emir göndermez, kapıyı açmaz.

Kurallar:
- Her dilim borsa filtrelerine uyar (minNotional, step).
- Notional yetmiyorsa dilim sayısı gerçekçi biçimde küçültülür.
- Son dilim yuvarlama farkını alır: dilimler toplamı = istenen notional.
- `sent` her zaman False, `live_allowed` her zaman False.
"""
from __future__ import annotations

import math
from typing import Any

MAX_DILIM = 50


def _yuvarla(v: float, adim: float, *, asagi: bool = True) -> float:
    if adim <= 0:
        return float(v)
    ondalik = max(0, -int(round(math.log10(adim))) if adim < 1 else 0)
    if asagi:
        # 1e-6 adım toleransı: 8.9999999e-05 gibi float sınırları bir adım
        # kaybettirmesin (ölçüldü: TWAP toplamı 9e-05 yerine 8e-05 çıkıyordu).
        return round(math.floor(v / adim + 1e-6) * adim, ondalik)
    return round(round(v / adim) * adim, ondalik)


def _temel_hata(neden: str) -> dict[str, Any]:
    return {"ok": False, "reason": neden, "slices": [], "sent": False,
            "live_allowed": False, "verdict": "NO-GO"}


def twap_plan(notional_try: float, *, slices: int, duration_min: float,
              price: float, min_notional: float = 10.0,
              step: float = 0.0) -> dict[str, Any]:
    """Eşit büyüklük + eşit zaman aralığı (Time-Weighted Average Price)."""
    try:
        notional = float(notional_try)
        fiyat = float(price)
        sure = float(duration_min)
        dilim = int(slices)
    except (TypeError, ValueError):
        return _temel_hata("gecersiz_parametre")
    if notional <= 0 or fiyat <= 0 or sure <= 0 or dilim < 1:
        return _temel_hata("pozitif_olmayan_parametre")
    dilim = min(dilim, MAX_DILIM)
    # Her dilim minNotional'ı aşmalı; aşamıyorsa dilim sayısını küçült.
    ust = int(notional // max(min_notional, 1e-9))
    if ust < 1:
        return _temel_hata("minNotional_alti")
    dilim = max(1, min(dilim, ust))
    # Toplam yürütülebilir miktar bir kez hesaplanır; dilimler bunun üzerinden
    # bölüştürülür (her dilimde floor almak son dilimde 1 adım kaybettiriyordu).
    toplam_qty = _yuvarla(notional / fiyat, step)
    if toplam_qty <= 0:
        return _temel_hata("step_alti_miktar")
    parca = notional / dilim
    aralik = sure / dilim
    plan: list[dict[str, Any]] = []
    kalan_qty = toplam_qty
    for i in range(dilim):
        if i < dilim - 1:
            qty = min(_yuvarla(parca / fiyat, step), kalan_qty)
        else:
            qty = kalan_qty
        if qty <= 0:
            return _temel_hata("step_alti_miktar")
        kalan_qty = round(kalan_qty - qty, 12)
        plan.append({"i": i + 1, "at_min": round(i * aralik, 3),
                     "notional_try": round(qty * fiyat, 4), "qty": qty,
                     "price": fiyat, "type": "LIMIT"})
    toplam = round(sum(x["notional_try"] for x in plan), 4)
    return {
        "ok": True, "algo": "twap", "slices": plan, "slice_count": len(plan),
        "duration_min": sure, "interval_min": round(aralik, 3),
        "total_notional_try": toplam,
        "requested_notional_try": round(notional, 4),
        "min_notional_try": min_notional,
        "sent": False, "live_allowed": False, "verdict": "NO-GO",
        "not": "icra planıdır; emir gönderilmez, merkezi kapıyı açmaz",
    }


def iceberg_plan(notional_try: float, *, visible_try: float, price: float,
                 min_notional: float = 10.0,
                 step: float = 0.0) -> dict[str, Any]:
    """Görünen miktar sabit, kalan gizli: iceberg dilimleri."""
    try:
        notional = float(notional_try)
        gorunen = float(visible_try)
        fiyat = float(price)
    except (TypeError, ValueError):
        return _temel_hata("gecersiz_parametre")
    if notional <= 0 or fiyat <= 0 or gorunen <= 0:
        return _temel_hata("pozitif_olmayan_parametre")
    gorunen = max(gorunen, float(min_notional))
    toplam_qty = _yuvarla(notional / fiyat, step)
    if toplam_qty <= 0:
        return _temel_hata("step_alti_miktar")
    adet = min(MAX_DILIM, max(1, int(math.ceil(notional / gorunen))))
    plan: list[dict[str, Any]] = []
    kalan_qty = toplam_qty
    for i in range(adet):
        if i < adet - 1:
            qty = min(_yuvarla(gorunen / fiyat, step), kalan_qty)
        else:
            qty = kalan_qty
        if qty <= 0:
            return _temel_hata("step_alti_miktar")
        kalan_qty = round(kalan_qty - qty, 12)
        plan.append({"i": i + 1, "notional_try": round(qty * fiyat, 4),
                     "qty": qty, "price": fiyat, "type": "LIMIT",
                     "gorunen": True})
    return {
        "ok": True, "algo": "iceberg", "slices": plan, "slice_count": len(plan),
        "visible_try": gorunen, "total_notional_try": round(
            sum(x["notional_try"] for x in plan), 4),
        "requested_notional_try": round(notional, 4),
        "sent": False, "live_allowed": False, "verdict": "NO-GO",
        "not": "görünen dilim planıdır; emir gönderilmez, NO-GO",
    }


def plan(algo: str, notional_try: float, *, price: float, slices: int = 5,
         duration_min: float = 30.0, visible_try: float = 25.0,
         min_notional: float = 10.0, step: float = 0.0) -> dict[str, Any]:
    """Tek giriş noktası: algo='twap' | 'iceberg'."""
    ad = str(algo or "").strip().lower()
    if ad == "twap":
        return twap_plan(notional_try, slices=slices, duration_min=duration_min,
                         price=price, min_notional=min_notional, step=step)
    if ad == "iceberg":
        return iceberg_plan(notional_try, visible_try=visible_try, price=price,
                            min_notional=min_notional, step=step)
    return _temel_hata(f"bilinmeyen_algo:{ad or '-'}")
