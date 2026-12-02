# -*- coding: utf-8 -*-
"""KULLANICI KILAVUZU — 32 NO-GO kontrolünü 5 kategoride özetler.

Meta ::HATIRLAT21: kontrol sayısı arttıkça NO-GO mesajı kayboluyor; yeni
kullanıcı neyi neden görüyor anlamalı. Bu modül tek sayfalık özet üretir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

CATEGORIES: dict[str, tuple[str, ...]] = {
    "1. Edge var mı? (istatistik)": (
        "HAC / Newey-West", "PBO / CSCV", "Holm çoklu test",
        "Meta-labeling denetimi", "Alpha bozunumu", "Purged K-Fold + CPCV",
        "Parametre duyarlılığı", "Strateji karşılaştırma",
    ),
    "2. Gerçekte uygulanabilir mi? (maliyet)": (
        "Adverse selection", "Kapasite", "Maliyet rejimi", "Kuyruk / dolum",
        "Ücret duyarlılığı", "Emir tipi (piyasa vs limit)", "Vergi sonrası net",
        "Veri sağlayıcı maliyet/fayda", "Likidite derinliği",
    ),
    "3. Risk ve sermaye": (
        "Sermaye koruma (Kelly)", "Stres / kara kuğu", "VaR / CVaR",
        "Portföy çeşitlendirme", "Rejim geçiş ömrü",
    ),
    "4. Veri ve sistem sağlığı": (
        "Veri kalitesi / gecikme", "Bağımsız kod denetimi", "Paper forward",
        "NO-GO izleme / uyarı", "Performans / önbellek",
        "Yedekleme / kurtarma", "Güvenlik / gizli bilgi", "Sağlamlık matrisi",
        "Karar defteri izi", "Grid P&L ayrıştırma",
    ),
    "5. Cihaz ve çalışma": (
        "Mobil ↔ PC ardışık kuyruk (seq, heartbeat)",
    ),
}


def total_controls() -> int:
    return sum(len(v) for v in CATEGORIES.values())


def summary(*, verdict: str = "NO-GO") -> dict[str, Any]:
    """Tek sayfalık kılavuz metni."""
    lines = [
        "# HSC BORS ANALİZ — KULLANICI KILAVUZU",
        "",
        f"**Karar: {verdict}** — canlı işlem kapalı, gerçek para emri gönderilmez.",
        "Aşağıdaki kontrollerin hiçbiri kâr iddiası değildir; hepsi ",
        "\"neden işlem açmıyoruz?\" sorusunu yanıtlar.",
        "",
    ]
    for title, items in CATEGORIES.items():
        lines.append(f"## {title}")
        for item in items:
            lines.append(f"- {item}")
        lines.append("")
    lines += [
        "## Ne yapabilirsiniz?",
        "- **KÂR MERKEZİ**: 32 kontrolün canlı sonuçları ve gerekçeleri.",
        "- **Cihaz aynası**: mobil ↔ PC sıralı komut akışı (2 sn heartbeat).",
        "- **Paper raporu**: tamamlanmış kurgusal işlemler, maliyet sonrası net.",
        "",
        "Bir kontrol GO döndüğü an otomatik canlı işlem AÇILMAZ;",
        "4 kapı (WF / DSR / PBO / net>0) ve paper kanıtı ayrıca gerekir.",
    ]
    return {"ok": True, "text": "\n".join(lines),
            "categories": len(CATEGORIES), "controls": total_controls(),
            "verdict": verdict, "live_allowed": False}


def audit() -> dict[str, Any]:
    s = summary()
    ok = s["controls"] >= 30 and s["categories"] >= 5
    return {"ok": True, "go": False, "verdict": "NO-GO" if ok else "İNCELENECEK",
            "controls": s["controls"], "categories": s["categories"],
            "reason": ("kılavuz yalnızca anlaşılabilirlik sağlar; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
