"""HABER DUYGU ANALİZİ (Türkçe + İngilizce finans sözlüğü).

Amaç: KAP/borsa başlıklarından olumlu/olumsuz yön çıkarmak. Saf sözlük
tabanlıdır; iddia değil, ölçülebilir ve test edilebilir bir tahmindir.

- Türkçe küçük harfe çevirme İ/ı doğru yapılır.
- Başlık başına eşleşen sözcükler ağırlıklarıyla toplanır; toplam
  ``normalize`` ile -1..+1 aralığına sıkıştırılır.
- Ağ YOK, emir YOK; yalnızca metin.

Kullanım:
    from ui import duygu_analizi
    r = duygu_analizi.skor(["Şirket kâr açıkladı", "Hisseye tedbir geldi"])
"""
from __future__ import annotations

import re
from typing import Any

#: Olumlu finans sözcükleri (küçük harf, Türkçe + İngilizce).
OLUMLU: dict[str, float] = {
    "kâr": 1.0, "kar ": 0.5, "kârı": 1.0, "artış": 0.8, "arttı": 0.8,
    "büyüme": 0.8, "büyüdü": 0.8, "rekor": 1.0, "temettü": 0.8,
    "yatırım": 0.4, "anlaşma": 0.8, "sözleşme": 0.8, "ihale": 0.8,
    "ortaklık": 0.6, "onay": 0.5, "olumlu": 0.8, "yükseliş": 0.8,
    "hedef fiyat yükseldi": 1.0, "al": 0.3, "güçlü": 0.5,
    "profit": 1.0, "growth": 0.8, "record": 1.0, "dividend": 0.8,
    "agreement": 0.8, "contract": 0.8, "approval": 0.5, "bullish": 0.8,
    "beat": 0.8, "upgrade": 0.8, "partnership": 0.6, "buyback": 0.8,
}
#: Olumsuz finans sözcükleri.
OLUMSUZ: dict[str, float] = {
    "zarar": 1.0, "düşüş": 0.8, "düştü": 0.8, "kayıp": 0.8,
    "tedbir": 0.8, "askıya": 0.8, "durdurma": 0.8, "durduruldu": 0.8,
    "iptal": 0.8, "ceza": 1.0, "soruşturma": 1.0, "dava": 0.8,
    "iflas": 1.2, "konkordato": 1.2, "olumsuz": 0.8, "düşüş": 0.8,
    "risk": 0.5, "uyarı": 0.5, "sat": 0.3, "zayıf": 0.5,
    "loss": 1.0, "decline": 0.8, "lawsuit": 0.8, "investigation": 1.0,
    "penalty": 1.0, "bankruptcy": 1.2, "downgrade": 0.8, "bearish": 0.8,
    "miss": 0.8, "halt": 0.8, "suspend": 0.8, "risk": 0.5,
}
#: Borsa tedbiri/askıya alma ipuçları (intraday halt).
ACIL = ("tedbir", "askıya", "durdurma", "durduruldu", "halt", "suspend")


def _kucult(metin: str) -> str:
    """Türkçe uyumlu küçük harf (İ -> i, I -> ı)."""
    return (str(metin or "").replace("İ", "i").replace("I", "ı")
            .lower())


def _baslik_metni(item: Any) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        icerik = item.get("content")
        if isinstance(icerik, dict) and icerik.get("title"):
            return str(icerik["title"])
        return str(item.get("title") or item.get("baslik") or "")
    return str(item or "")


def skor(basliklar: list[Any] | None, *, normalize: float = 6.0) -> dict[str, Any]:
    """Başlık listesinden -1..+1 duygu skoru ve eşleşen sözcükler."""
    metinler = [_baslik_metni(x) for x in (basliklar or [])][:12]
    pozitif = negatif = 0.0
    eslesen: list[dict[str, Any]] = []
    for baslik in metinler:
        k = _kucult(baslik)
        if not k.strip():
            continue
        for kelime, agirlik in OLUMLU.items():
            if kelime in k:
                pozitif += agirlik
                eslesen.append({"baslik": baslik[:80], "kelime": kelime,
                                "yon": "+", "agirlik": agirlik})
        for kelime, agirlik in OLUMSUZ.items():
            if kelime in k:
                negatif += agirlik
                eslesen.append({"baslik": baslik[:80], "kelime": kelime,
                                "yon": "-", "agirlik": agirlik})
    ham = pozitif - negatif
    try:
        sk = max(-1.0, min(1.0, ham / max(float(normalize), 1e-9)))
    except (TypeError, ValueError):
        sk = 0.0
    etiket = "olumlu" if sk > 0.05 else ("olumsuz" if sk < -0.05 else "nötr")
    return {"ok": True, "skor": round(sk, 4), "etiket": etiket,
            "baslik_sayisi": len(metinler), "pozitif": round(pozitif, 3),
            "negatif": round(negatif, 3), "eslesen": eslesen[:20],
            "live_allowed": False, "go": False}


def acil_mi(basliklar: list[Any] | None) -> dict[str, Any]:
    """Başlıklarda işlem durdurma/askıya alma ipucu var mı?"""
    bulunan = []
    for x in basliklar or []:
        k = _kucult(_baslik_metni(x))
        for kelime in ACIL:
            if kelime in k:
                bulunan.append({"baslik": _baslik_metni(x)[:80], "kelime": kelime})
                break
    return {"acil": bool(bulunan), "bulunan": bulunan[:10],
            "live_allowed": False}


def analiz() -> dict[str, Any]:
    return {"olumlu_kelime": len(OLUMLU), "olumsuz_kelime": len(OLUMSUZ),
            "acil_kelime": len(ACIL), "verdict": "NO-GO", "live_allowed": False}


__all__ = ["OLUMLU", "OLUMSUZ", "ACIL", "skor", "acil_mi", "analiz"]
