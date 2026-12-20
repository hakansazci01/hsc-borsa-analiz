"""Gözlemlenebilirlik — ANA PANEL için TEK snapshot.

Alanlar: son döngü zamanı, veri yaşı, açık pozisyon sayısı + nominali,
günlük Kar/Zarar, son hata (zaman + maskeli kısa mesaj). Veri yoksa
``bilinmiyor`` döner; değer uydurulmaz. Ağır katman/emir/ağ YOK.
"""
from __future__ import annotations

import math
import time
from typing import Any

from ui import data_freshness, error_log, risk_brakes, takilma_uyarisi, tr_scalper

BILINMIYOR = "bilinmiyor"


def _sayi(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _son_dongu(simdi: float) -> dict[str, Any]:
    d = takilma_uyarisi.durum(simdi=simdi)
    yas = _sayi(d.get("yas_sn"))
    tur = d.get("tur")
    if yas is None:
        return {"tur": tur, "yas_sn": None, "zaman": BILINMIYOR,
                "metin": BILINMIYOR}
    an = simdi - yas
    zaman = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(an))
    return {"tur": tur, "yas_sn": round(yas, 1), "zaman": zaman,
            "metin": f"tur {tur} · {zaman} ({yas:.0f} sn önce)"}


def _veri_yasi(simdi: float, symbol: str) -> dict[str, Any]:
    c = data_freshness.check(symbol=symbol, now=simdi)
    yas = _sayi(c.get("age_sec"))
    if yas is None:
        return {"yas_sn": None, "taze": None, "sembol": symbol.upper(),
                "metin": BILINMIYOR, "kanit": c.get("evidence", "BAYAT")}
    return {"yas_sn": round(yas, 2), "taze": not bool(c.get("stale")),
            "sembol": symbol.upper(), "metin": f"{yas:.1f} sn",
            "kanit": c.get("evidence", "TAZE")}


def _acik_pozisyon() -> dict[str, Any]:
    try:
        d = tr_scalper._load()
    except Exception:
        d = None
    if not isinstance(d, dict):
        return {"sayi": None, "nominal_tl": None, "metin": BILINMIYOR}
    if "positions" in d and isinstance(d.get("positions"), list):
        poz = d["positions"]
    elif isinstance(d.get("position"), dict):
        poz = [d["position"]]
    elif d:
        poz = []
    else:
        return {"sayi": None, "nominal_tl": None, "metin": BILINMIYOR}
    nominal = 0.0
    nominal_bilinmiyor = False
    for p in poz:
        if not isinstance(p, dict):
            nominal_bilinmiyor = True
            continue
        c = _sayi(p.get("cost"))
        if c is None:
            q = _sayi(p.get("qty"))
            fiyat = _sayi(p.get("avg_entry") if p.get("avg_entry") is not None
                          else p.get("entry"))
            if q is None or fiyat is None:
                nominal_bilinmiyor = True
                continue
            c = q * fiyat
        nominal += max(0.0, c)
    if nominal_bilinmiyor:
        return {"sayi": len(poz), "nominal_tl": None,
                "metin": f"{len(poz)} · nominal {BILINMIYOR}"}
    return {"sayi": len(poz), "nominal_tl": round(nominal, 2),
            "metin": f"{len(poz)} · {nominal:,.2f} TL"}


def _gunluk_kar_zarar(simdi: float) -> dict[str, Any]:
    try:
        st = risk_brakes._load()
    except Exception:
        st = None
    if not isinstance(st, dict) or not st:
        return {"tl": None, "metin": BILINMIYOR}
    gun = time.strftime("%Y-%m-%d", time.localtime(simdi))
    if str(st.get("day") or "") != gun:
        return {"tl": None, "metin": BILINMIYOR}
    net = _sayi(st.get("day_net_pnl"))
    if net is None:
        r = _sayi(st.get("day_realized_pnl"))
        u = _sayi(st.get("day_unrealized_pnl"))
        net = None if r is None or u is None else r + u
    if net is None:
        return {"tl": None, "metin": BILINMIYOR}
    return {"tl": round(net, 2), "metin": f"{net:+.2f} TL"}


def _son_hata() -> dict[str, Any]:
    try:
        h = error_log.son_hata()
    except Exception:
        h = {}
    zaman = str(h.get("zaman") or BILINMIYOR)
    mesaj = str(h.get("mesaj") or BILINMIYOR)
    return {"var": bool(h.get("var")), "zaman": zaman, "mesaj": mesaj}


def snapshot(simdi: float | None = None, symbol: str = "BTC_TRY") -> dict[str, Any]:
    """Tüm gözlem değerleri tek çağrıda; eksik veri 'bilinmiyor'."""
    an = time.time() if simdi is None else float(simdi)
    son_dongu = _son_dongu(an)
    veri_yasi = _veri_yasi(an, symbol)
    acik = _acik_pozisyon()
    gunluk = _gunluk_kar_zarar(an)
    hata = _son_hata()
    return {
        "ok": True,
        "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(an)),
        "son_dongu": son_dongu,
        "veri_yasi": veri_yasi,
        "acik_pozisyon": acik,
        "gunluk_kar_zarar": gunluk,
        "son_hata": hata,
        "live_allowed": False,
    }
