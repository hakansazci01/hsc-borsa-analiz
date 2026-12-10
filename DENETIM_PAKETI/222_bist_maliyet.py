"""::DEV226 — BIST gün içi işlem maliyeti ve başa baş hesabı.

Kaynak: 2026 BIST tarifeleri ve gün içi işlem maliyet incelemesi.
- Aracı kurum komisyonu: işlem tutarı üzerinden, kurum tarifesine göre.
- BSMV: komisyonun %5'i.
- Borsa payı: işlem hacminin 0,25 baz puanı.
- Takas komisyonu: işlem hacminin milyonda 4'ü.
- Örtük: alış-satış makasının yarısı + kayma.

Vergi: gerçek kişiler için BIST pay kazancında tevkifat %0 (2026);
asıl yük komisyon/makas/kaymadır.

Bu modül yalnızca hesaplama yapar; emir göndermez, GO vermez.
"""
from __future__ import annotations

from typing import Any


def gidis_donus_maliyeti(*, komisyon: float = 0.0005, bsmv: float = 0.05,
                         borsa_payi: float = 0.000025,  # 0,25 baz puan
                         takas: float = 0.000004, fiyat: float = 25.0,
                         adim: float = 0.02, kayma: float = 0.0001) -> float:
    """Gidiş-dönüş toplam maliyet (yüzde)."""
    if fiyat <= 0:
        fiyat = 25.0
    tek_yon = (komisyon * (1.0 + bsmv) + borsa_payi + takas
               + (adim / fiyat) / 2.0 + kayma)
    return round(2.0 * tek_yon * 100.0, 6)


def basabas_kazanma_orani(ort_kazanc: float, ort_kayip: float,
                          maliyet_pct: float) -> float | None:
    """Maliyet sonrası başa baş için gereken kazanma oranı.

    ``ort_kazanc`` ve ``ort_kayip`` yüzde cinsinden (örn. 0.6 = %0,6).
    """
    # Üçü de aynı birimde (ondalık) olmalı: girdiler yüzde, maliyet de yüzde.
    w = float(ort_kazanc) / 100.0
    loss_pct = float(ort_kayip) / 100.0
    c = float(maliyet_pct) / 100.0
    if w <= 0 or loss_pct <= 0:
        return None
    return round((loss_pct + c) / (w + loss_pct), 6)


def profil(komisyon: float = 0.0005, fiyat: float = 25.0,
           adim: float = 0.02) -> dict[str, Any]:
    """Araştırmadaki varsayılan senaryonun özeti."""
    maliyet = gidis_donus_maliyeti(komisyon=komisyon, fiyat=fiyat, adim=adim)
    return {
        "ok": True,
        "komisyon_pct": round(komisyon * 100, 4),
        "gidis_donus_pct": maliyet,
        "basabas": {
            "0.3/0.3": basabas_kazanma_orani(0.3, 0.3, maliyet),
            "0.6/0.6": basabas_kazanma_orani(0.6, 0.6, maliyet),
            "0.9/0.6": basabas_kazanma_orani(0.9, 0.6, maliyet),
            "1.2/0.6": basabas_kazanma_orani(1.2, 0.6, maliyet),
        },
        "verdict": "NO-GO", "live_allowed": False,
    }
