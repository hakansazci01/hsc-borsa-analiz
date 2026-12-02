# -*- coding: utf-8 -*-
"""::DEV — ÇOKLU TEST DÜZELTMESİ (Benjamini-Hochberg FDR).

303 coin tarayıp en iyi 17'sini seçmek, test sayısı hesaba katılmadığında
kazançlı görünen şans eseri sonuçlar üretir. Araştırma: tek yanlış pozitif
sermayeye bağlandığında FWER/FDR disiplini gerekir; FDR tarama için uygundur.

BH kuralı: p_(k) <= (k/m)*q; geçen en büyük k'ye kadar olanlar korunur.
q = 0.10 (kabul edilen yanlış keşif oranı).
"""
from __future__ import annotations

from typing import Any

Q_FDR = 0.10


def bh_filtre(adaylar: list[dict[str, Any]], q: float = Q_FDR) -> dict[str, Any]:
    """p-değerlerine BH uygula; geçenleri ve eşikleri döndür."""
    sirali = sorted(adaylar,
                    key=lambda r: float(r.get("p_value") if r.get("p_value") is not None else 1.0))
    m = len(sirali)
    if m == 0:
        return {"ok": True, "gecen": [], "esik": 0.0, "m": 0}
    gecen_sayisi = 0
    for k, row in enumerate(sirali, 1):
        p = float(row.get("p_value") if row.get("p_value") is not None else 1.0)
        if p <= (k / m) * q:
            gecen_sayisi = k
    gecen = [r.get("sembol") for r in sirali[:gecen_sayisi]]
    esik = (gecen_sayisi / m) * q if gecen_sayisi else 0.0
    return {"ok": True, "gecen": gecen, "esik": round(esik, 6),
            "m": m, "q": q,
            "reddedilen": [r.get("sembol") for r in sirali[gecen_sayisi:]]}
