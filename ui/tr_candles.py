"""
Binance TR gerçek mum verisi — TEK doğru kaynak (borsapy / BTCTurk).

Kritik: global Binance (api.binance.com / api.binance.me) KULLANILMAZ.
www.binance.tr/open/v1/klines endpoint'i 404 döndüğü için, TR mum verisi
borsapy'nin BTCTurk grafiği üzerinden alınır. Sembol `BTC_TRY` → `BTCTRY`.

Yalnızca okuma. Emir, ağ emir çağrısı, secret YOK.
"""

from __future__ import annotations

import time
from typing import Any

import pandas as pd

SUPPORTED = ("5m", "15m", "1h", "4h", "1d")
_COLS = ["Open", "High", "Low", "Close", "Volume"]

# Süreç içi TTL önbellek — test/doğrulama sırasında aynı (sembol, aralık, limit)
# için tekrar tekrar ağa çıkmayı önler. 60 sn TTL, veri bayatlığını sınırlar.
_CACHE: dict[tuple[str, str, int], tuple[float, pd.DataFrame]] = {}
CACHE_TTL_SEC = 60.0
CACHE_STATS = {"hits": 0, "misses": 0}
# ::ONAY28 — sessiz hata yok: son hata ve sayaclar gozlemlenebilir.
LAST_ERROR: dict[str, Any] | None = None
ERROR_COUNT: dict[str, int] = {"exception": 0, "empty": 0,
                               "missing_columns": 0, "invalid": 0}


def _record_error(kind: str, detail: Any = "") -> None:
    global LAST_ERROR
    ERROR_COUNT[kind] = int(ERROR_COUNT.get(kind, 0)) + 1
    LAST_ERROR = {"kind": kind, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                  "detail": str(detail)[:160], "live_allowed": False}


def clear_cache() -> None:
    _CACHE.clear()


def normalize_symbol(symbol: str) -> str:
    """BTC_TRY / BTC-TRY / BTCTRY → BTCTRY (borsapy/TR formatı)."""
    return str(symbol).upper().replace("-", "").replace("_", "")


def _period_for(interval: str, limit: int) -> str:
    bars_per_day = {"5m": 288, "15m": 96, "1h": 24, "4h": 6, "1d": 1}.get(interval, 96)
    days = max(int(limit), 1) / max(bars_per_day, 1)
    if days <= 31:
        return "1mo"
    if days <= 93:
        return "3mo"
    if days <= 186:
        return "6mo"
    if days <= 366:
        return "1y"
    return "2y"


def fetch(symbol: str, interval: str = "15m", limit: int = 100) -> pd.DataFrame | None:
    """TR OHLCV DataFrame veya None. Veri yoksa uydurma YOK."""
    iv = str(interval).lower()
    if iv == "1m":  # btcturk grafiği 1m desteklemiyor — 5m'ye düş, dürüst etiketle
        iv = "5m"
    if iv not in SUPPORTED:
        return None
    key = (normalize_symbol(symbol), iv, int(limit))
    cached = _CACHE.get(key)
    if cached and (time.time() - cached[0]) < CACHE_TTL_SEC:
        CACHE_STATS["hits"] += 1
        return cached[1].copy(deep=True)
    frame = None
    # ::ONAY28 — tek gecici hata veri kaybina yol acmasin: 1 short retry.
    for _attempt in range(2):
        try:
            import borsapy as bp

            frame = bp.Crypto(normalize_symbol(symbol)).history(
                period=_period_for(iv, int(limit)), interval=iv
            )
            break
        except Exception as exc:
            _record_error("exception", f"{type(exc).__name__}: {exc}")
            frame = None
    if frame is None or getattr(frame, "empty", True):
        _record_error("empty", f"attempts=2 interval={iv}")
        return None
    out = pd.DataFrame(frame)
    missing = [c for c in _COLS if c not in out.columns]
    if missing:
        _record_error("missing_columns", ",".join(str(x) for x in missing))
        return None
    out = out[_COLS].copy()
    for c in _COLS:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.dropna(subset=["Close"])
    out = out[out["Close"] > 0]
    if out.empty:
        _record_error("invalid", "close<=0 veya NaN")
        return None
    out.attrs["source"] = "borsapy/BTCTurk"
    out.attrs["symbol"] = normalize_symbol(symbol)
    out.attrs["interval"] = iv
    result = out.tail(max(int(limit), 1)).copy(deep=True)
    CACHE_STATS["misses"] += 1
    _CACHE[key] = (time.time(), result.copy(deep=True))
    return result


def last_price(symbol: str) -> float | None:
    frame = fetch(symbol, interval="5m", limit=1)
    if frame is None or frame.empty:
        return None
    value = float(frame["Close"].iloc[-1])
    return value if value > 0 else None
