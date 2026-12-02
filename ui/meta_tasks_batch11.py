"""META 11. PARTİ — haftalık takip, güvenlik, hız, maker karşılaştırma, v1.2.

1) Haftalık özet: sadece net + HODL + durum.
2) Gizli anahtar/şifre taraması — kodda sır yok kanıtı.
3) Açılış süresi >2 sn ise uyarı.
4) Maker iade/komisyon karşılaştırması (internet verisiyle).
5) v1.2 yapılacaklar — test yazılmadan uygulama YOK.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import re
from typing import Any


def weekly_summary(net_pct: Any, hodl_pct: Any, state: str) -> dict[str, Any]:
    def num(v: Any) -> str:
        try:
            return f"{float(v):.4f}%"
        except (TypeError, ValueError):
            return "—"
    return {
        "net": num(net_pct), "hodl": num(hodl_pct),
        "durum": str(state or "DURAKLAT").strip().upper()[:20],
        "fields": 3, "live_allowed": False,
    }


_SECRET = re.compile(
    r"(api[_-]?key|secret[_-]?key|passphrase|private[_-]?key)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{12,}",
    re.IGNORECASE,
)


def secret_free_scan(sources: Any) -> dict[str, Any]:
    if not isinstance(sources, (list, tuple)):
        return {"ok": False, "clean": False, "reason": "secret:veri_yok",
                "live_allowed": False}
    hits = []
    for src in sources:
        if isinstance(src, str) and _SECRET.search(src):
            hits.append(_SECRET.search(src).group(0)[:40])
    return {"ok": True, "scanned": len(sources), "hits": len(hits),
            "clean": not hits, "reason": "secret:bulundu" if hits else "",
            "live_allowed": False}


def startup_guard(open_seconds: Any, max_seconds: float = 2.0) -> dict[str, Any]:
    try:
        value = float(open_seconds)
    except (TypeError, ValueError):
        return {"ok": False, "warn": True, "reason": "startup:veri_yok",
                "live_allowed": False}
    warn = bool(value > max_seconds)
    return {"ok": True, "seconds": value, "max_seconds": max_seconds,
            "warn": warn, "reason": "startup:2sn_asildi" if warn else "",
            "live_allowed": False}


# Kaynak: Binance resmi fee sayfası + bağımsız derlemeler (Kasım 2026), web araması.
MAKER_COMPARISON = [
    {"exchange": "Binance global (Regular)", "maker_pct": 0.10, "taker_pct": 0.10,
     "bnb_discount_pct": 0.075, "note": "spot maker=taker; indirim VIP1'den baslar"},
    {"exchange": "Binance TR (bizim model)", "maker_pct": 0.09, "taker_pct": 0.15,
     "bnb_discount_pct": None, "note": "maker = taker x 0.6 varsayimi; BNB indirimi varsayilmadi"},
    {"exchange": "OKX (regular)", "maker_pct": 0.08, "taker_pct": 0.10,
     "bnb_discount_pct": None, "note": "karsilastirma referansi"},
]


def maker_comparison() -> dict[str, Any]:
    return {"ok": True, "rows": MAKER_COMPARISON,
            "caveat": "Binance TR resmi fee tablosu dogrulanmadi; 0.09 varsayimsal",
            "live_allowed": False}


V12_TODO = [
    "Binance TR resmi fee tablosunu dogrula (0.09 varsayimi yerine)",
    "BNB indirimi mumkun mu, maliyet modeline ekle",
    "Daha uzun OOS (200+ bar) ile grid arastirmasini tekrarla",
    "Gerçek paper dolumlardan TCA verisi biriktir",
    "Yeni hipotez yalnızca test + ön kayıt ile başlat",
]


def v12_backlog() -> dict[str, Any]:
    return {"ok": True, "version": "v1.2", "items": V12_TODO,
            "applied": False, "live_allowed": False}
