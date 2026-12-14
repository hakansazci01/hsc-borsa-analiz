"""MARUZİYET TAVANI + PORTFÖY ISISI (risk).

Portföy ısısı = açık pozisyonların toplam riskinin sermayeye oranı:
her pozisyonun riski = pozisyon değeri × stop yüzdesi (yoksa varsayılan).

- ``kontrol``: yeni pozisyon açılmadan önce tavanları denetler (fail-closed).
- ``isit``: anlık ısı, maruziyet ve sembol konsantrasyonu.
- Emir göndermez, kapıyı açmaz; yalnızca karar verir (NO-GO).

Pozisyon sözlüğü esnektir: ``deger_try``/``risk_try`` varsa kullanılır; yoksa
``adet*entry`` değeri ve ``micro_stop_pct``/varsayılan stop oranı türetilir.
"""
from __future__ import annotations

import math
from typing import Any

VARSAYILAN_STOP_PCT = 5.0      # stop bilgisi yoksa muhafazakâr varsayım (%)
MAX_ISI_PCT = 12.0             # toplam açık risk / sermaye
MAX_MARUZIYET_PCT = 90.0       # pozisyon değeri / sermaye
MAX_SEMBOL_PCT = 50.0          # tek sembol değeri / sermaye


def _f(x: Any, varsayilan: float = 0.0) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return varsayilan
    return v if math.isfinite(v) else varsayilan


def pozisyon_ozet(poz: dict[str, Any]) -> dict[str, float]:
    """Tek pozisyonun TRY değeri ve riski (bilinen alanlardan)."""
    deger = _f(poz.get("deger_try"))
    if deger <= 0:
        deger = _f(poz.get("adet") or poz.get("qty")) * _f(
            poz.get("last") or poz.get("entry"))
    risk = _f(poz.get("risk_try"))
    if risk <= 0:
        stop = _f(poz.get("micro_stop_pct"), 0.0)
        stop_pct = stop * 100.0 if 0 < stop < 1 else (stop or VARSAYILAN_STOP_PCT)
        risk = max(deger, 0.0) * max(stop_pct, 0.0) / 100.0
    return {"deger_try": round(max(deger, 0.0), 4),
            "risk_try": round(max(risk, 0.0), 4)}


def isit(pozisyonlar: dict[str, Any], sermaye: float) -> dict[str, Any]:
    """Anlık ısı/maruziyet/konsantrasyon özeti."""
    cap = _f(sermaye)
    deger = risk = 0.0
    semboller: dict[str, float] = {}
    for sym, poz in (pozisyonlar or {}).items():
        if not isinstance(poz, dict):
            continue
        o = pozisyon_ozet(poz)
        deger += o["deger_try"]
        risk += o["risk_try"]
        semboller[str(sym)] = round(semboller.get(str(sym), 0.0) + o["deger_try"], 4)
    en_buyuk = max(semboller.values()) if semboller else 0.0
    return {
        "sermaye": round(cap, 2),
        "pozisyon_sayisi": len(semboller),
        "toplam_deger_try": round(deger, 2),
        "toplam_risk_try": round(risk, 2),
        "isi_pct": round(risk / cap * 100.0, 3) if cap > 0 else None,
        "maruziyet_pct": round(deger / cap * 100.0, 3) if cap > 0 else None,
        "en_buyuk_sembol_pct": (round(en_buyuk / cap * 100.0, 3) if cap > 0 else None),
        "semboller": semboller,
        "live_allowed": False, "go": False,
    }


def kontrol(pozisyonlar: dict[str, Any], sermaye: float, *,
            yeni_deger: float = 0.0, yeni_risk: float = 0.0,
            max_isi_pct: float = MAX_ISI_PCT,
            max_maruziyet_pct: float = MAX_MARUZIYET_PCT,
            max_sembol_pct: float = MAX_SEMBOL_PCT) -> dict[str, Any]:
    """Yeni pozisyon açılabilir mi? Tavan aşılırsa İZİN YOK (fail-closed)."""
    cap = _f(sermaye)
    if cap <= 0:
        return {"izin": False, "neden": "sermaye_yok",
                "live_allowed": False, "go": False}
    yeni_deger = max(_f(yeni_deger), 0.0)
    yeni_risk = max(_f(yeni_risk), 0.0)
    anlik = isit(pozisyonlar, cap)
    isi = (anlik["toplam_risk_try"] + yeni_risk) / cap * 100.0
    maruz = (anlik["toplam_deger_try"] + yeni_deger) / cap * 100.0
    en_buyuk = max([anlik["en_buyuk_sembol_pct"] or 0.0,
                    yeni_deger / cap * 100.0])
    neden = ""
    if isi > float(max_isi_pct):
        neden = f"isi_tavani: %{isi:.2f} > %{float(max_isi_pct):.1f}"
    elif maruz > float(max_maruziyet_pct):
        neden = f"maruziyet_tavani: %{maruz:.2f} > %{float(max_maruziyet_pct):.1f}"
    elif en_buyuk > float(max_sembol_pct):
        neden = f"sembol_konsantrasyonu: %{en_buyuk:.2f} > %{float(max_sembol_pct):.1f}"
    return {
        "izin": neden == "", "neden": neden,
        "isi_pct": round(isi, 3), "maruziyet_pct": round(maruz, 3),
        "en_buyuk_sembol_pct": round(en_buyuk, 3),
        "tavanlar": {"isi": max_isi_pct, "maruziyet": max_maruziyet_pct,
                     "sembol": max_sembol_pct},
        "anlik": anlik,
        "live_allowed": False, "go": False,
    }


def analiz() -> dict[str, Any]:
    return {"tavanlar": {"isi_pct": MAX_ISI_PCT,
                         "maruziyet_pct": MAX_MARUZIYET_PCT,
                         "sembol_pct": MAX_SEMBOL_PCT},
            "varsayilan_stop_pct": VARSAYILAN_STOP_PCT,
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["VARSAYILAN_STOP_PCT", "MAX_ISI_PCT", "MAX_MARUZIYET_PCT",
           "MAX_SEMBOL_PCT", "pozisyon_ozet", "isit", "kontrol", "analiz"]
