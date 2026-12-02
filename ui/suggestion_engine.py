# -*- coding: utf-8 -*-
"""AKILLI PARAMETRE ÖNERİ MOTORU — Meta ::DEV14.

Geçmiş NET/eğilim/NO-GO nedenlerinden SEZGİSEL öneri üretir.
ASLA otomatik uygulanmaz: apply/yazma fonksiyonu YOK, config'e dokunmaz.
Salt okunur, paper-only, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

from ui import decision_audit as da, run_history as rh


def _rules(hist: dict[str, Any], dec: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    reasons = dec.get("by_reason", {}) or {}
    text = " ".join(str(k) for k in reasons).lower()
    trend = str(hist.get("trend", ""))
    nets = [float(p["net"]) for p in hist.get("points", [])
            if isinstance(p.get("net"), (int, float))]

    if "hodl" in text:
        out.append({
            "code": "gozden_gecir_grid_araligi",
            "title": "Grid aralığı ve maliyet eşiğini gözden geçir",
            "rationale": "HODL üstünlüğü sağlanamadı; fırsat maliyeti doğrulandı. "
                         "Bu bir DOĞRULUK önerisidir, otomatik değişiklik YOK.",
            "evidence": {"hodl_neden_sayisi": sum(
                v for k, v in reasons.items() if "hodl" in str(k).lower())},
        })
    if "net" in text or "maliyet" in text or (nets and sum(nets) <= 0):
        out.append({
            "code": "azalt_turnover",
            "title": "İşlem sıklığını / turnover'ı azaltmayı değerlendir",
            "rationale": "Maliyet sonrası NET negatif; komisyon yükü getiriyi yiyor. "
                         "Öneri yalnızca özet, karar kullanıcıda.",
            "evidence": {"net_nokta": len(nets),
                         "net_toplam": round(sum(nets), 4) if nets else None},
        })
    if "edge" in text or "kanıt" in text:
        out.append({
            "code": "edge_kanitini_yenile",
            "title": "Edge kanıtını yeni walk-forward run ile yenile",
            "rationale": "Edge kanıtı eksik/bayat; öneri motoru kanıt üretmez, "
                         "yalnızca gereksinimi hatırlatır.",
            "evidence": {"karar_sayisi": dec.get("records", 0)},
        })
    if trend == "bozuluyor":
        out.append({
            "code": "parametre_degisimini_durdur",
            "title": "Parametre değişimini durdur, önce doğrula",
            "rationale": "NET eğilimi bozuluyor; aynı dönemde yeni parametrizenin "
                         "etkisini ayırt etmek zorlaşır.",
            "evidence": {"egilim": trend},
        })
    if not out:
        out.append({
            "code": "veri_topla",
            "title": "Daha fazla karar kaydı topla",
            "rationale": "Yeterli örüntü yok; öneri üretmek için kanıt biriktir.",
            "evidence": {"karar_sayisi": dec.get("records", 0)},
        })
    for s in out:
        s["applied"] = False
        s["live_allowed"] = False
    return out[:3]


def suggest() -> dict[str, Any]:
    hist = rh.series()
    dec = da.audit()
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "suggestions": _rules(hist, dec),
            "applied_any": False,
            "reason": ("öneriler sezgiseldir, ASLA otomatik uygulanmaz; "
                       "GO kanıtı değildir")}


def audit() -> dict[str, Any]:
    s = suggest()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "suggestions": len(s["suggestions"]), "applied_any": False,
            "live_allowed": False}
