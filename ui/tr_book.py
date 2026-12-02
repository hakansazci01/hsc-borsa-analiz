# -*- coding: utf-8 -*-
"""::DEV — BINANCE TR GERÇEK EMİR DEFTERİ KOTASYONU (tek canlı TR fiyat kaynağı).

Neden bu modül var (ölçüldü, 01.12.2026):
- `www.binance.tr/open/v1/ticker/price` **404** döndürüyor; `tr_scalper.price`
  bu yüzden ölü endpoint'e gidip BTCTurk'e (borsapy) düşüyordu.
- BTCTurk farklı bir borsa: ölçülen sapma SENT'te -%1.46, SOL'da -%0.45.
  Bu, tur komisyonunun (%0.4) katları kadar hatalı bir "gerçek fiyat"tır.
- BTCTurk BNB/HEI/NIGHT/ACT/OPG'yi hiç listelemiyor → o coinlerde fiyat yok.
- Buna karşılık `www.binance.tr/open/v1/market/depth?symbol=HEI_TRY` **çalışıyor**
  ve gerçek alış/satış kotasyonunu veriyor.

Bu modül yalnızca OKUR; emir göndermez. Sembol daima `BASE_TRY` biçiminde
(alt çizgili) gönderilir; alt çizgisiz biçim borsada 2802 hatası veriyor.
"""
from __future__ import annotations

import time
from typing import Any

ENDPOINT = "/open/v1/market/depth"
CACHE_TTL_SEC = 5.0
_LEVELS = 5
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

# Sembol son ekleri: TRY ve USDT. Alt çizgisiz gelirse son 3/4 karakter ayrılır.
_QUOTES = ("TRY", "USDT")


def norm_symbol(symbol: str) -> str:
    """`HEITRY` / `hei-try` / `HEI_TRY` → `HEI_TRY` (borsanın istediği biçim)."""
    s = str(symbol or "").upper().replace("-", "_").replace("/", "_").strip()
    if "_" in s:
        return s
    for q in _QUOTES:
        if s.endswith(q) and len(s) > len(q):
            return f"{s[:-len(q)]}_{q}"
    return s


def _fetch_book(symbol: str, fetch: Any = None) -> dict[str, Any]:
    """Ham emir defteri: {'ok','bid','ask','mid','bids','asks','reason'}."""
    sym = norm_symbol(symbol)
    if fetch is not None:
        try:
            ok, data = fetch(ENDPOINT, {"symbol": sym, "limit": _LEVELS})
        except Exception as exc:  # pragma: no cover - ağ hatası
            return {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:100]}"}
    else:
        try:
            from ui import binance_tr_bot as _bt

            ok, data = _bt._request(ENDPOINT,
                                    {"symbol": sym, "limit": _LEVELS},
                                    signed=False)
        except Exception as exc:
            return {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:100]}"}
    if not ok or not isinstance(data, dict):
        return {"ok": False, "reason": "borsa yanıtı yok"}
    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    bids = payload.get("bids") or []
    asks = payload.get("asks") or []
    if not bids and not asks:
        return {"ok": False, "reason": "emir defteri boş"}
    try:
        bid = float(bids[0][0]) if bids else 0.0
        ask = float(asks[0][0]) if asks else 0.0
    except (TypeError, ValueError, IndexError):
        return {"ok": False, "reason": "kotasyon çözülemedi"}
    if bid <= 0 and ask <= 0:
        return {"ok": False, "reason": "geçersiz kotasyon"}
    if bid > 0 and ask > 0:
        mid = (bid + ask) / 2.0
    else:
        mid = bid or ask
    return {"ok": True, "symbol": sym, "bid": bid or None, "ask": ask or None,
            "mid": mid, "bids": bids, "asks": asks,
            "spread_bps": ((ask / bid - 1.0) * 10000.0) if (bid > 0 and ask > 0) else None,
            "ts": time.time(), "reason": ""}


def quote(symbol: str, *, fetch: Any = None,
          ttl: float | None = None) -> dict[str, Any]:
    """Gerçek Binance TR kotasyonu (5 sn önbellek). Veri yoksa ok=False."""
    sym = norm_symbol(symbol)
    now = time.time()
    use_ttl = CACHE_TTL_SEC if ttl is None else max(0.0, float(ttl))
    if fetch is None:
        hit = _CACHE.get(sym)
        if hit and now - hit[0] < use_ttl:
            return hit[1]
    book = _fetch_book(sym, fetch)
    if fetch is None and book.get("ok"):
        _CACHE[sym] = (now, book)
    return book


def bid(symbol: str, *, fetch: Any = None) -> float | None:
    """Satışta gerçekten alınabilecek fiyat (en iyi alış)."""
    q = quote(symbol, fetch=fetch)
    return float(q["bid"]) if q.get("ok") and q.get("bid") else None


def ask(symbol: str, *, fetch: Any = None) -> float | None:
    """Alışta gerçekten ödenecek fiyat (en iyi satış)."""
    q = quote(symbol, fetch=fetch)
    return float(q["ask"]) if q.get("ok") and q.get("ask") else None


def mid(symbol: str, *, fetch: Any = None) -> float | None:
    """Değerleme için orta fiyat."""
    q = quote(symbol, fetch=fetch)
    return float(q["mid"]) if q.get("ok") and q.get("mid") else None


def deep_bids(symbol: str, *, fetch: Any = None) -> float:
    """İlk 5 seviyenin toplam alış derinliği (TRY)."""
    q = quote(symbol, fetch=fetch)
    if not q.get("ok"):
        return 0.0
    try:
        return sum(float(p) * float(v) for p, v in q.get("bids") or [])
    except (TypeError, ValueError):
        return 0.0


def clear_cache() -> None:
    _CACHE.clear()


def durum() -> dict[str, Any]:
    return {"ok": True, "endpoint": ENDPOINT, "cache_ttl_sn": CACHE_TTL_SEC,
            "cache_boyut": len(_CACHE), "order_sent": False,
            "verdict": "NO-GO", "live_allowed": False}
