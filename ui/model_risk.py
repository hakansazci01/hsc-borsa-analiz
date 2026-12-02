# -*- coding: utf-8 -*-
"""MODEL RİSKİ — 36 kontrolün varsayım haritası ve kırılma etkisi.

Meta ::HATIRLAT27: her modül bir varsayıma dayanıyor; varsayım kırılınca kontrol
sessizce yanlış sonuç verebilir. Bu modül hangi varsayımın hangi kontrolü
etkilediğini açıkça listeler.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

# modül → [(varsayım, kırılırsa ne olur), ...]
ASSUMPTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "triple_barrier": (
        ("2σ/1σ bariyerleri sabit", "etiket dağılımı bozulur, precision yanlış"),
        ("sigma expanding (causal)", "look-ahead girerse sonuş şişer"),
    ),
    "meta_labeling": (
        ("ikincil model yönü değiştirmez", "yön filtreye kayarsa alpha iddiası doğar"),
        ("DSR eşiği 0.95", "eşik düşürülürse NO-GO yanlış kırılabilir"),
    ),
    "alpha_decay": (
        ("üstel bozunma", "bozunma doğrusal ise yarı ömür yanlış"),
        ("IC tam örneklem tahmini", "küçük örnekte gürültülü"),
    ),
    "purged_cv": (
        ("t1 doğru hesaplanmış", "yanlış t1 sızıntıya yol açar"),
        ("embargo yeterli", "kısa embargo komşu bilgi sızdırır"),
    ),
    "cost_regime": (
        ("spread/kayma katsayıları", "gerçek spread farklıysa maliyet yanlış"),
        ("pct→bp = 10000", "100 kullanılırsa maliyet 100x küçük görünür"),
    ),
    "queue_fill": (
        ("P(dolma)=1−exp(−λT/(Q+1))", "akış/iptal oranları bilinmezse olasılık yanlış"),
        ("dolum aleyhe seçilir", "seçim yoksa adverse drift eksik kalır"),
    ),
    "data_quality": (
        ("15dk gecikme sabit", "değişken gecikme IC kaymasını büyütür"),
        ("barlar eksiksiz", "boşluklar backtest'i iyimser yapar"),
    ),
    "capital": (
        ("Kelly f*=p−q/b", "p/b yanlış tahmin edilirse aşırı pozisyon"),
        ("zararda mahsup yok", "vergi senaryosu ülkeye göre değişir"),
    ),
    "grid": (
        ("envanter 2x sermaye ile sınırlı", "sınırsız envanter gerçeksiz kayıp üretir"),
        ("seviye geçişinde dolum", "gerçek kuyrukta dolum <1"),
    ),
    "stress": (
        ("ardışık kayıp serisi kara kuğu", "tek fiyat şoku yanıltıcı olabilir"),
    ),
    "funding": (
        ("%10/yıl fonlama senaryosu", "gerçek oran yok; sonuç parametrik"),
    ),
    "security": (
        ("canlı bayrakları kapalı", "bir bayrak açılırsa sızıntı etkisi KRİTİK olur"),
    ),
    "all": (
        ("paper_only=True", "tek istisna tüm güvenliği bozar"),
        ("NO-GO varsayılan", "GO kanıtı gelmeden karar değişmez"),
    ),
}


def list_assumptions(module: str | None = None) -> dict[str, Any]:
    """Varsayım listesini döndür (modüle göre filtrelenebilir)."""
    if module:
        items = ASSUMPTIONS.get(str(module))
        if items is None:
            return {"ok": False, "reason": "varsayim:modul_yok", "live_allowed": False}
        data = {module: items}
    else:
        data = ASSUMPTIONS
    total = sum(len(v) for v in data.values())
    return {"ok": True, "assumptions": data, "modules": len(data),
            "total": total, "live_allowed": False}


def impact(broken: Any) -> dict[str, Any]:
    """Kırılan varsayım anahtarlarına göre etkilenen modülleri bul."""
    keys = {str(x) for x in (broken or [])}
    affected = []
    for mod, items in ASSUMPTIONS.items():
        hits = [a for a, _ in items if a in keys]
        if hits or "all" in keys:
            affected.append({"module": mod, "broken": hits or ["global"],
                             "impacts": [d for a, d in items if a in hits]})
    return {"ok": True, "affected": affected, "count": len(affected),
            "live_allowed": False}


def audit(*, broken: Any = None) -> dict[str, Any]:
    a = list_assumptions()
    im = impact(broken)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "modules": a["modules"], "total_assumptions": a["total"],
            "affected_modules": im["count"],
            "reason": ("model riski listesi varsayımları görünür kılar; "
                       "kırılma durumunda ilgili kontrol geçersiz sayılır, GO üretmez"),
            "live_allowed": False}
