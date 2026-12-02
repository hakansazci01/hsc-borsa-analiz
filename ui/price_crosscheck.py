# -*- coding: utf-8 -*-
"""İKİNCİ FİYAT KAYNAĞI ÇAPRAZ DOĞRULAMA — Meta ::DEV26 + Gemini.

Birincil kaynak (tr_candles / borsapy) ile ikincil salt-okunur ticker
karşılaştırılır; sapma uyarısı üretir. Ağ YALNIZCA OKUMA, anahtar YOK,
emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import math
import urllib.request
from typing import Any, Callable

from ui import tr_candles

DEFAULT_BASE = "https://www.binance.tr"
OK_PCT = 0.5
WARN_PCT = 2.0
Getter = Callable[[str], dict[str, Any]]


def _last_close(symbol: str, interval: str = "1m") -> float | None:
    frame = tr_candles.fetch(symbol, interval, 5)
    if frame is None or getattr(frame, "empty", True):
        return None
    vals = [float(v) for v in frame["Close"].tolist()[-5:]
            if isinstance(v, (int, float)) and math.isfinite(float(v))]
    return vals[-1] if vals else None


def secondary_price(symbol: str, *, getter: Getter | None = None,
                    base_url: str = DEFAULT_BASE) -> float | None:
    ticker = str(symbol).upper().replace("-", "").replace("_", "")
    url = f"{base_url.rstrip('/')}/api/v3/ticker/price?symbol={ticker}"
    get = getter or (lambda u: json.loads(
        urllib.request.urlopen(u, timeout=5).read().decode("utf-8")))
    try:
        data = get(url)
        price = float(data.get("price", 0))
        return price if math.isfinite(price) and price > 0 else None
    except Exception:
        return None  # fail-closed


def crosscheck(symbol: str = "BTC_TRY", *, interval: str = "1m",
               getter: Getter | None = None,
               primary: Callable[[str, str], float | None] | None = None
               ) -> dict[str, Any]:
    p = (primary or _last_close)(symbol, interval)
    if p is not None:
        from ui import data_freshness as fresh
        fresh.mark_verified(symbol, note="crosscheck")  # ::DEV27
    s = secondary_price(symbol, getter=getter)
    if p is None or s is None:
        status, deviation = "VERI_YOK", None
    else:
        deviation = round(abs(float(p) - float(s)) / float(p) * 100.0, 4)
        status = "OK" if deviation < OK_PCT else (
            "UYARI" if deviation < WARN_PCT else "SAPMA")
    return {"ok": status != "VERI_YOK", "verdict": "NO-GO",
            "symbol": str(symbol).upper(), "status": status,
            "primary": p, "secondary": s, "deviation_pct": deviation,
            "thresholds": {"ok_pct": OK_PCT, "warn_pct": WARN_PCT},
            "live_allowed": False,
            "reason": "çapraz doğrulama kanıttır, GO kanıtı değildir"}


def audit() -> dict[str, Any]:
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "sources": 2}
