"""PİYASA YAPICILIĞI (paper) — çift taraflı kotasyon, envanter sınırı.

Hummingbot'un çekirdek fikrinin ölçülebilir, emirsiz bir simülasyonu:
- Önceki kapanış etrafında alış/satış kotasyonları konur (yarım spread).
- Alış: düşük fiyat kotasyonun altına indiyse dolar.
- Satış: yüksek fiyat kotasyonun üstüne çıktıysa dolar (envanter varsa).
- Envanter TRY cinsinden sınırlanır; komisyon her dolumda düşülür.

Bu modül YALNIZCA ölçüm/plan üretir: gerçek emir göndermez, ağa çıkmaz,
canlı izin vermez (NO-GO).
"""
from __future__ import annotations

import math
from typing import Any


def _seri(x: Any) -> list[float]:
    out = []
    for v in ([] if x is None else x):
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f) and f > 0:
            out.append(f)
    return out


def simulate(close: Any, high: Any, low: Any, capital: float = 506.0, *,
             spread_pct: float = 0.10, max_envanter_pct: float = 50.0,
             lot_pct: float = 10.0, commission_pct: float = 0.0010,
             envanter_kaydirma: float = 0.0,
             trend_sma: int = 0) -> dict[str, Any]:
    """Basit piyasa yapıcı simülasyonu; maliyet sonrası net ve dolum sayısı.

    ``envanter_kaydirma`` (0..1): uzun envanterde kotasyonları aşağı çekerek
    satışı, kısa envanterde yukarı çekerek alımı teşvik eder (0 = eski davranış).
    ``trend_sma`` > 0 ise fiyat bu ortalamanın altındayken YENİ ALIM yapılmaz.
    """
    c, h, l = _seri(close), _seri(high), _seri(low)
    n = min(len(c), len(h), len(l))
    try:
        cap = float(capital)
        yay = float(spread_pct) / 100.0
        envanter_tavan = max(0.0, float(max_envanter_pct)) / 100.0 * cap
        lot = max(0.0, float(lot_pct)) / 100.0 * cap
        kom = max(0.0, float(commission_pct))
        kaydirma = min(max(float(envanter_kaydirma), 0.0), 1.0)
        sma = max(int(trend_sma), 0)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_parametre", "live_allowed": False}
    if n < 20 or cap <= 0 or yay <= 0 or envanter_tavan <= 0 or lot <= 0:
        return {"ok": False, "reason": "veri_yetersiz", "live_allowed": False}

    nakit, adet = cap, 0.0
    ucret = 0.0
    dolum = 0
    en_yuksek_envanter = 0.0
    for i in range(1, n):
        orta = c[i - 1]
        yari = orta * yay / 2.0
        alim_serbest = True
        if sma and i >= sma:
            alim_serbest = orta >= sum(c[i - sma:i]) / sma
        envanter_orani = (adet * orta / envanter_tavan
                          if envanter_tavan > 0 else 0.0)
        kaydir = orta * yay * kaydirma * max(min(envanter_orani, 1.0), -1.0)
        alis, satis = orta - yari - kaydir, orta + yari - kaydir
        envanter_try = adet * orta
        if alim_serbest and l[i] <= alis and envanter_try < envanter_tavan:
            miktar = min(lot, envanter_tavan - envanter_try)
            maliyet = miktar * (1.0 + kom)
            if maliyet <= nakit and miktar > 0:
                adet += miktar / alis
                nakit -= maliyet
                ucret += miktar * kom
                dolum += 1
                # Tavan, alım maliyeti üzerinden ölçülür (sonraki fiyat artışı
                # envanterin PİYASA değerini yükseltir; bu kârdır, ihlal değil).
                en_yuksek_envanter = max(en_yuksek_envanter, adet * alis)
        if adet > 0 and h[i] >= satis:
            sat_adet = min(adet, lot / satis)
            if sat_adet > 0:
                brut = sat_adet * satis
                adet -= sat_adet
                nakit += brut * (1.0 - kom)
                ucret += brut * kom
                dolum += 1

    son = nakit + adet * c[n - 1]
    net = son - cap
    return {"ok": True, "net": round(net, 4),
            "gross": round(net + ucret, 4), "cost": round(ucret, 4),
            "fills": dolum, "son_envanter_try": round(adet * c[n - 1], 4),
            "max_envanter_try": round(en_yuksek_envanter, 4),
            "envanter_tavani_try": round(envanter_tavan, 4),
            "spread_pct": spread_pct, "live_allowed": False, "go": False,
            "not": "paper simülasyon; emir yok"}


def analiz() -> dict[str, Any]:
    return {"model": "cift tarafli kotasyon + envanter tavani + komisyon",
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["simulate", "analiz"]
