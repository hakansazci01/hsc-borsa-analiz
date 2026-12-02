# -*- coding: utf-8 -*-
"""::DEV239 — KALDIRAÇ HESAPLAYICI / RİSK SİMÜLATÖRÜ (kağıt).

Kaldıraçlı işlemde yatırımcı marj (teminat) koyar, işlem tutarının
tamamı üzerinden kâr/zarar oluşur:

    işlem_tutari = marj × kaldıraç
    kâr/zarar = fiyat_değişimi_% × işlem_tutari
    teminat_oranı = özkaynak / işlem_tutari

Teminat belli bir seviyenin altına düşerse margin call / likidasyon
olur. Türkiye'de kaldıraçlı döviz işlemleri SPK denetimine tabidir;
bu sistemde GERÇEK kaldıraçlı emir YOK, yalnızca eğitim simülasyonu.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import order_gate

MAINTENANCE_MARGIN = 0.20  # likidasyon eşiği (örnek, broker'a göre değişir)
MAX_LEVERAGE = 100.0


def plan(margin_try: float, leverage: float, *, entry: float,
         stop_pct: float = 1.0, take_pct: float = 1.0,
         maintenance: float = MAINTENANCE_MARGIN) -> dict[str, Any]:
    """Marj + kaldıraç için işlem planı ve risk sınırları."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "live_allowed": False}
    m = float(margin_try)
    k = float(leverage)
    px = float(entry)
    if m <= 0 or px <= 0 or not (1.0 <= k <= MAX_LEVERAGE):
        return {"ok": True, "ran": False, "reason": "geçersiz parametre",
                "verdict": "NO-GO", "live_allowed": False}
    notional = m * k
    birim = notional / px
    zarar_try = notional * float(stop_pct) / 100.0
    kâr_try = notional * float(take_pct) / 100.0
    likidasyon_fiyat = px * (1.0 - float(maintenance) / k)
    return {"ok": True, "ran": True, "marj_try": round(m, 2),
            "kaldiraç": k, "islem_tutari_try": round(notional, 2),
            "birim": round(birim, 8), "giris_fiyati": px,
            "stop_pct": float(stop_pct), "take_pct": float(take_pct),
            "zarar_try": round(zarar_try, 2), "kar_try": round(kâr_try, 2),
            "likidasyon_fiyati": round(likidasyon_fiyat, 6),
            "risk_marj_orani": round(zarar_try / m, 6),
            "order_sent": False, "verdict": "NO-GO", "live_allowed": False}


def simulate(margin_try: float, leverage: float,
             returns_pct: list[float], *,
             maintenance: float = MAINTENANCE_MARGIN) -> dict[str, Any]:
    """Getiri serisi üzerinde özkaynak ve likidasyon simülasyonu."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "live_allowed": False}
    m = float(margin_try)
    k = float(leverage)
    if m <= 0 or not (1.0 <= k <= MAX_LEVERAGE):
        return {"ok": True, "ran": False, "reason": "geçersiz parametre",
                "verdict": "NO-GO", "live_allowed": False}
    notional = m * k
    equity = m
    likide = False
    for r in returns_pct:
        equity += notional * float(r) / 100.0
        if equity < notional * float(maintenance):
            likide = True
            break
    seri = np.asarray(returns_pct, dtype=float)
    return {"ok": True, "ran": True, "son_ozkaynak_try": round(equity, 2),
            "likidasyon": likide,
            "en_iyi_bar_pct": round(float(np.max(seri)), 6) if len(seri) else 0.0,
            "en_kotu_bar_pct": round(float(np.min(seri)), 6) if len(seri) else 0.0,
            "order_sent": False, "verdict": "NO-GO", "live_allowed": False}
