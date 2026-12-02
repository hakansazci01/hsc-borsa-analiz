# -*- coding: utf-8 -*-
"""::DEV242 — TÜM coinlerin gerçek verisiyle kapsamlı taranması.

Kullanıcı: "bütün coinlerin verilerine göre araştırma yapsın; popüler
olmayan ama kâr edebileceğimiz düşük sistemlerle yürüyenleri de inceleyelim;
her ihtimali değerlendirelim."

Bu modül katalogdaki TÜM sembolleri (530) gerçek kline verisiyle tarar:
- fiyat, 24s değişim, oynaklık (ATR %), hacim,
- yükseliş olasılığı (geçmiş veriden, ileriye bakış yok),
- likidite ve maliyet eşiği,
- popüler olmayan/düşük hacimli adaylar ayrıca işaretlenir.

Sıralama kâr iddiası değildir; GERÇEK EMİR YOK, sonuç her zaman NO-GO.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np

from ui import order_gate, public_klines, sembol_katalogu as sk

ROOT = Path(__file__).resolve().parent.parent

VARSAYILAN_MALIYET = 0.5  # tur maliyeti % (gerçek komisyon kalibrasyonu)


def alinabilirlik(*, olasilik_pct: float | None, atr_pct: float,
                  likidite_usd: float, degisim24: float,
                  cost_pct: float) -> dict[str, Any]:
    """Gerçek ölçümlerden 0–100 'alınabilirlik' puanı (kâr vaadi değil).

    Bileşenler: olasılık üstünlüğü, maliyeti aşacak hareket alanı,
    likidite, trend uyumu ve aşırı yükselişe (kovalama) ceza.
    """
    if olasilik_pct is None:
        return {"puan": 0.0, "neden": "olasılık yok"}
    p = max(0.0, min(50.0, (float(olasilik_pct) - 50.0) * 2.0))
    hareket = max(0.0, min(30.0, float(atr_pct) / max(0.1, float(cost_pct)) * 5.0))
    lik = max(0.0, min(20.0, float(np.log10(max(1.0, likidite_usd))) * 2.5))
    uyum = 10.0 if (float(degisim24) >= 0 and float(olasilik_pct) >= 55) else (
        4.0 if abs(float(degisim24)) < 3 else 0.0)
    ceza = 15.0 if abs(float(degisim24)) > 30 else 0.0
    puan = round(max(0.0, min(100.0, p + hareket + lik + uyum - ceza)), 3)
    return {"puan": puan, "olasilik": round(p, 2), "hareket": round(hareket, 2),
            "likidite": round(lik, 2), "uyum": uyum, "ceza": ceza}


def _sembol_tara(sembol: str, *, total: int = 200,
                 cost_pct: float = VARSAYILAN_MALIYET,
                 fetch: Any = None) -> dict[str, Any] | None:
    getter = fetch or public_klines.fetch
    try:
        global_sembol = sembol.replace("_TRY", "USDT").upper()
        satirlar = getter(global_sembol, "1h", total=total)
        if not satirlar or len(satirlar) < 80:
            return None
        kapanis = [float(r[4]) for r in satirlar if float(r[4]) > 0]
        hacim = [float(r[5]) for r in satirlar if r[5] is not None]
        if len(kapanis) < 80:
            return None
        p = np.asarray(kapanis, dtype=float)
        son = float(p[-1])
        degisim24 = (son / float(p[-25]) - 1.0) * 100.0 if len(p) > 25 else 0.0
        atr = float(np.mean(np.abs(np.diff(p[-20:])) / p[-20:-1])) * 100.0
        ort_hacim = float(np.mean(hacim[-24:])) if hacim else 0.0
        # Olasılık: yalnızca geçmişe bakarak, son 120 bar üzerinde.
        from ui import olasilik_portfoy as op

        probs = op.probabilities({global_sembol: kapanis[-160:]})
        olasilik = float(probs[global_sembol][-1]) if global_sembol in probs else None
        likidite = ort_hacim * son
        dusuk_hacim = likidite < 100_000.0
        puan = alinabilirlik(
            olasilik_pct=olasilik * 100 if olasilik is not None else None,
            atr_pct=atr, likidite_usd=likidite, degisim24=degisim24,
            cost_pct=cost_pct)
        return {"sembol": sembol, "fiyat": round(son, 6),
                "degisim24": round(degisim24, 4),
                "alinabilirlik": puan["puan"],
                "olasilik_pct": round(olasilik * 100, 3) if olasilik is not None else None,
                "oynaklik_pct": round(atr, 4),
                "likidite_usd": round(likidite, 2),
                "dusuk_hacim": dusuk_hacim,
                "maliyet_pct": float(cost_pct),
                "gerekli_hareket_pct": float(cost_pct),
                "uygun": bool(olasilik is not None and olasilik * 100 >= 55.0
                             and atr >= float(cost_pct)),
                "verdict": "NO-GO"}
    except Exception:
        return None


def tara(*, semboller: list[str] | None = None, workers: int = 12,
         total: int = 200, cost_pct: float = VARSAYILAN_MALIYET,
         fetch: Any = None, limit: int | None = None) -> dict[str, Any]:
    """Tüm kataloğu paralel tara; uygun adayları olasılığa göre sırala."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    semboller = semboller or sk.semboller()
    if limit:
        semboller = semboller[:int(limit)]
    sonuclar: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(2, int(workers))) as havuz:
        gorevler = {havuz.submit(_sembol_tara, s, total=total,
                                 cost_pct=cost_pct, fetch=fetch): s
                    for s in semboller}
        for g in as_completed(gorevler):
            try:
                r = g.result()
                if r:
                    sonuclar.append(r)
            except Exception:
                continue
    uygun = [r for r in sonuclar if r["uygun"]]
    uygun.sort(key=lambda r: (r["alinabilirlik"], r["olasilik_pct"] or 0),
               reverse=True)
    dusuk_hacimli = [r for r in uygun if r["dusuk_hacim"]]
    return {"ok": True, "ran": True, "taranan": len(semboller),
            "okunan": len(sonuclar), "uygun": uygun,
            "dusuk_hacimli": dusuk_hacimli,
            "order_sent": False, "verdict": "NO-GO", "go": False,
            "live_allowed": False}


def snapshot() -> dict[str, Any]:
    gate = order_gate.status()
    return {"ok": True, "katalog": len(sk.semboller()),
            "paper_only": bool(gate.get("paper_only")),
            "live_allowed": bool(gate.get("live_allowed")),
            "verdict": "NO-GO", "go": False}
