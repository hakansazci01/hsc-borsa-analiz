"""ÇOK BORSA ADAPTERİ (F2) — herkese açık fiyat uçları, ANAHTARSIZ, salt okunur.

Amaç: tek borsa varsayımını kaldırmak. Bu modül yalnızca HERKESE AÇIK fiyat
verisi okur (emir, hesap, anahtar YOK). Gerçek emir yönlendirmesi ayrı bir
yetki konusudur ve emir kapısı NO-GO oldukça kapalıdır.

Sembol modeli tek: ``quote_currency.ayristir`` → taban + quote.
    BTC_TRY  -> BTC/TRY     BTCUSDT -> BTC/USDT

``fiyat(sembol, borsa, getter=...)`` testte ağsız çalışır: getter(url) verilir.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Any, Callable

from ui import quote_currency as qc

Getter = Callable[[str], Any]

#: Borsa başına herkese açık uç ve yanıt ayrıştırıcı.
BORSALAR: dict[str, dict[str, Any]] = {
    "binance": {
        "ad": "Binance Global",
        "url": "https://api.binance.com/api/v3/ticker/price?symbol={bitisik}",
        "sembol": lambda b, q: f"{b}{q}",
        "anahtar": lambda d: d.get("price"),
    },
    "bybit": {
        "ad": "Bybit",
        "url": "https://api.bybit.com/v5/market/tickers?category=spot&symbol={bitisik}",
        "sembol": lambda b, q: f"{b}{q}",
        "anahtar": lambda d: (((d.get("result") or {}).get("list") or [{}])[0]
                              or {}).get("lastPrice"),
    },
    "okx": {
        "ad": "OKX",
        "url": "https://www.okx.com/api/v5/market/ticker?instId={tireli}",
        "sembol": lambda b, q: f"{b}-{q}",
        "anahtar": lambda d: ((d.get("data") or [{}])[0] or {}).get("last"),
    },
    "kraken": {
        "ad": "Kraken",
        "url": "https://api.kraken.com/0/public/Ticker?pair={kraken}",
        "sembol": lambda b, q: f"{ {'BTC': 'XBT'}.get(b, b) }{q}",
        "anahtar": lambda d: next(iter(((d.get("result") or {}).values())), {})
                               .get("c", [None])[0]
        if (d.get("result") or {}) else None,
    },
}

#: Kraken yanıtı farklı bir anahtar altında da dönebilir; ilk sonuç kullanılır.


def _oku(url: str, getter: Getter | None) -> Any:
    get = getter or (lambda u: json.loads(
        urllib.request.urlopen(u, timeout=8).read().decode("utf-8")))
    return get(url)


def fiyat(sembol: str, borsa: str, *, getter: Getter | None = None) -> dict[str, Any]:
    """Tek sembol için borsadan fiyat. Bilinmeyen borsa/çift -> ok=False."""
    b = BORSALAR.get(str(borsa or "").lower())
    if b is None:
        return {"ok": False, "reason": "bilinmeyen_borsa", "borsa": borsa,
                "live_allowed": False}
    a = qc.ayristir(sembol)
    if not a["base"] or not a["quote"]:
        return {"ok": False, "reason": "sembol_okunamadi", "sembol": sembol,
                "live_allowed": False}
    url = b["url"].format(bitisik=a["base"] + a["quote"],
                         tireli=f"{a['base']}-{a['quote']}",
                         kraken=b["sembol"](a["base"], a["quote"]))
    try:
        veri = _oku(url, getter)
        ham = b["anahtar"](veri if isinstance(veri, dict) else {})
        f = float(ham)
    except Exception as exc:  # fail-closed: uydurma fiyat yok
        return {"ok": False, "reason": f"veri_yok:{type(exc).__name__}",
                "borsa": borsa, "sembol": a["kanonik"], "live_allowed": False}
    if not (f > 0):
        return {"ok": False, "reason": "gecersiz_fiyat", "borsa": borsa,
                "sembol": a["kanonik"], "live_allowed": False}
    return {"ok": True, "borsa": str(borsa).lower(), "sembol": a["kanonik"],
            "base": a["base"], "quote": a["quote"], "fiyat": f,
            "kaynak": b["ad"], "canli_emir": False, "live_allowed": False,
            "go": False}


def karsilastir(sembol: str, *, borsalar: tuple[str, ...] = ("binance", "bybit", "okx"),
                getter: Getter | None = None) -> dict[str, Any]:
    """Aynı sembol için borsalar arası fiyat ve sapma (salt okunur)."""
    sonuc = {b: fiyat(sembol, b, getter=getter) for b in borsalar}
    gecerli = {b: r["fiyat"] for b, r in sonuc.items() if r.get("ok")}
    sapma = None
    if len(gecerli) >= 2:
        en, boy = max(gecerli.values()), min(gecerli.values())
        sapma = round((en / boy - 1) * 100, 4) if boy > 0 else None
    return {"ok": bool(gecerli), "sembol": qc.goster(sembol), "fiyatlar": sonuc,
            "gecerli_borsa": len(gecerli), "sapma_pct": sapma,
            "verdict": "NO-GO", "live_allowed": False, "go": False,
            "not": "salt okunur fiyat; emir yonlendirmesi yetki konusudur"}


def analiz() -> dict[str, Any]:
    return {"borsalar": {k: v["ad"] for k, v in BORSALAR.items()},
            "anahtar_gerekli": False, "canli_emir": False,
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["BORSALAR", "fiyat", "karsilastir", "analiz"]
