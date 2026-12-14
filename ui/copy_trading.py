"""COPY TRADING (KÂĞIT) — lider sinyallerini taklit et, maliyetle ölç.

Amaç: bir liderin AL/SAT sinyallerini takipçi sermayesine göre kopyalamanın
maliyet sonrası sonucunu ölçmek. Gerçek emir YOK; tümü kâğıt simülasyon.

- Her AL: pozisyon değeri = sermaye × kopya_oranı (kalan nakit ve pozisyon
  tavanıyla sınırlı), komisyon düşülür.
- Her SAT: o semboldeki tüm kopya pozisyonu kapatır, komisyon düşülür.
- Açık kalan pozisyonlar son fiyatla değerlenir.
- Kaldıraç yok, kısa yok; yalnızca spot mantığı.

Emir göndermez, ağa çıkmaz, canlı izin vermez (NO-GO).
"""
from __future__ import annotations

import math
from typing import Any


def _f(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def kopyala(sinyaller: list[dict[str, Any]], sermaye: float, *,
            kopya_orani: float = 0.10, max_pozisyon: int = 2,
            komisyon_pct: float = 0.0010) -> dict[str, Any]:
    """Lider sinyallerini kâğıt takipçiye uygula; maliyet sonrası sonucu ölç."""
    cap = _f(sermaye)
    if cap is None or not sinyaller:
        return {"ok": False, "reason": "veri_yok", "live_allowed": False}
    try:
        oran = min(max(float(kopya_orani), 0.0), 1.0)
        tavan = max(int(max_pozisyon), 1)
        kom = max(float(komisyon_pct), 0.0)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_parametre", "live_allowed": False}

    nakit = cap
    pozisyonlar: dict[str, dict[str, float]] = {}
    komisyon_toplam = 0.0
    kapanan: list[dict[str, Any]] = []
    islem = 0
    atlanan = 0
    for s in sinyaller:
        if not isinstance(s, dict):
            atlanan += 1
            continue
        sym = str(s.get("symbol") or "").upper()
        side = str(s.get("side") or "").upper()
        px = _f(s.get("price"))
        if not sym or px is None or side not in ("AL", "BUY", "LONG", "SAT", "SELL", "SHORT"):
            atlanan += 1
            continue
        if side in ("AL", "BUY", "LONG"):
            if sym in pozisyonlar or len(pozisyonlar) >= tavan:
                atlanan += 1
                continue
            miktar = min(cap * oran, nakit)
            if miktar <= 0:
                atlanan += 1
                continue
            ucret = miktar * kom
            adet = (miktar - ucret) / px
            nakit -= miktar
            komisyon_toplam += ucret
            pozisyonlar[sym] = {"adet": adet, "giris": px, "maliyet": miktar}
            islem += 1
        else:  # SAT
            poz = pozisyonlar.pop(sym, None)
            if poz is None:
                atlanan += 1
                continue
            brut = poz["adet"] * px
            ucret = brut * kom
            nakit += brut - ucret
            komisyon_toplam += ucret
            net = (brut - ucret) - poz["maliyet"]
            kapanan.append({"symbol": sym, "giris": round(poz["giris"], 8),
                            "cikis": round(px, 8),
                            "net_try": round(net, 4),
                            "net_pct": round(net / poz["maliyet"] * 100.0, 4)
                            if poz["maliyet"] else 0.0})
            islem += 1

    acik_deger = sum(p["adet"] * p["giris"] for p in pozisyonlar.values())
    son = nakit + acik_deger
    net = son - cap
    return {
        "ok": True, "sermaye": round(cap, 2), "islem": islem, "atlanan": atlanan,
        "kopya_orani": oran, "max_pozisyon": tavan,
        "kapanan": kapanan,
        "kapanan_sayisi": len(kapanan),
        "acik_pozisyon": {k: round(v["maliyet"], 2) for k, v in pozisyonlar.items()},
        "acik_maliyet": round(acik_deger, 2),
        "nakit": round(nakit, 2),
        "komisyon_try": round(komisyon_toplam, 4),
        "net_try": round(net, 4),
        "net_pct": round(net / cap * 100.0, 4),
        "kazanma": (round(sum(1 for k in kapanan if k["net_try"] > 0)
                          / len(kapanan), 4) if kapanan else None),
        "verdict": "NO-GO", "live_allowed": False, "go": False,
        "not": "kagit takip simülasyonu; emir gönderilmez",
    }


def lider_farki(lider_net_pct: float, takipci_net_pct: float) -> dict[str, Any]:
    """Takipçi lideri ne kadar geriden/iyi izliyor? (yüzde puan)"""
    try:
        a, b = float(lider_net_pct), float(takipci_net_pct)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz", "live_allowed": False}
    return {"ok": True, "fark_pp": round(b - a, 4),
            "takipci_daha_iyi": b > a,
            "live_allowed": False, "go": False}


def analiz() -> dict[str, Any]:
    return {"model": "lider sinyali -> kagit takip + komisyon + pozisyon tavani",
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["kopyala", "lider_farki", "analiz"]
