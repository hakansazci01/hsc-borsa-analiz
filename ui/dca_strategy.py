"""DCA (kademeli alım) kuralı — SALT ÖNERİ, emir yok.

Araştırma: `scripts/dca_varyant.py` (6 blok, %0,5 maliyet) DCA'nın RSI2'den
belirgin kötü olduğunu gösterdi; yine de opsiyonel strateji olarak tutulur.
Bu modül yalnızca saf kuralı tanımlar; gerçek emir üretmez.
"""
from __future__ import annotations

from typing import Any

VARSAYILAN_HER = 6      # her N barda bir alım
VARSAYILAN_HEDEF = 3.0  # ortalama maliyetin %3 üstünde kâr al
VARSAYILAN_MAX_BAR = 12


def giris_gerekli(bar: int, her: int = VARSAYILAN_HER) -> bool:
    """Her `her` barda bir alım yapılır (0 veya negatifse alım yok)."""
    try:
        return int(her) > 0 and int(bar) >= 0 and int(bar) % int(her) == 0
    except (TypeError, ValueError):
        return False


def ortalama_maliyet(adet: float, maliyet: float, yeni_adet: float,
                     yeni_fiyat: float) -> float:
    """Mevcut pozisyonla yeni alımın ağırlıklı ortalama maliyeti."""
    try:
        toplam = float(adet) + float(yeni_adet)
        if toplam <= 0:
            return 0.0
        return (float(adet) * float(maliyet)
                + float(yeni_adet) * float(yeni_fiyat)) / toplam
    except (TypeError, ValueError):
        return 0.0


def cikis_karari(ortalama: float, fiyat: float, bar_sayisi: int,
                 hedef_pct: float = VARSAYILAN_HEDEF,
                 max_bar: int = VARSAYILAN_MAX_BAR) -> tuple[bool, str]:
    """Hedef kâr ya da azami bar süresi dolunca çık."""
    try:
        ort, f = float(ortalama), float(fiyat)
        if ort <= 0 or f <= 0:
            return False, ""
        if f >= ort * (1 + float(hedef_pct) / 100.0):
            return True, f"hedef %{float(hedef_pct):.1f}"
        if int(bar_sayisi) >= int(max_bar):
            return True, f"{int(max_bar)} bar süre doldu"
        return False, ""
    except (TypeError, ValueError):
        return False, ""


def analiz() -> dict[str, Any]:
    return {"strateji": "dca", "her": VARSAYILAN_HER,
            "hedef_pct": VARSAYILAN_HEDEF, "max_bar": VARSAYILAN_MAX_BAR,
            "paper_only": True, "live_allowed": False, "verdict": "ONERI",
            "not": "kural katmanı; gerçek emir üretmez"}
