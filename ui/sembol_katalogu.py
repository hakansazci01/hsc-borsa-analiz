# -*- coding: utf-8 -*-
"""::DEV241 — TÜM coin kataloğu ve güncel fiyat (gerçek veri).

Binance TR'nin kamuya açık sembol listesi API anahtarı istediği için
katalog iki kaynaktan oluşur:
- Binance TR'de listeli bilinen 30 parite (tr_scalper.SYMBOLS),
- global Binance exchangeInfo üzerindeki TÜM TRADING USDT pariteleri
  (XXX_TRY biçiminde, USD/TRY ile çevrilerek).

Fiyatlar 1 dakikalık mumlardan okunur; 60 saniyelik bellek önbelleği
ile "güncel" kalır. Gerçek emir gönderilmez.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Any

from ui import bnb_public_data, public_klines, tr_scalper

ROOT = Path(__file__).resolve().parent.parent

EXCHANGE_URL = "https://api.binance.com/api/v3/exchangeInfo"
_CACHE: dict[str, Any] = {}
_CACHE_TTL = 60.0


def _get(url: str, timeout: int = 20) -> Any:
    req = urllib.request.Request(url,
                                 headers={"User-Agent": "Mozilla/5.0 (HSC)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def semboller(fetch_json: Any = None) -> list[str]:
    """TR listesi + global USDT pariteleri, tek ve sıralı."""
    def uret() -> list[str]:
        out = {s for s in tr_scalper.SYMBOLS}
        try:
            data = fetch_json(EXCHANGE_URL) if fetch_json else _get(EXCHANGE_URL)
            for row in data.get("symbols", []):
                if (row.get("status") == "TRADING"
                        and str(row.get("quoteAsset")) == "USDT"):
                    ad = str(row.get("baseAsset"))
                    if ad and not ad.endswith(("UP", "DOWN")):
                        out.add(f"{ad}_TRY")
        except Exception:
            pass
        return sorted(out)
    return _cached("semboller", uret)


def _cached(key: str, producer: Any) -> Any:
    now = time.time()
    item = _CACHE.get(key)
    if item and now - float(item[0]) < _CACHE_TTL:
        return item[1]
    value = producer()
    _CACHE[key] = (now, value)
    return value


def _global(sembol: str) -> str:
    return str(sembol).replace("_TRY", "USDT").upper()


def guncel_fiyat(sembol: str) -> dict[str, Any]:
    """1 dakikalık gerçek mumdan güncel fiyat + zaman damgası."""
    def uret() -> dict[str, Any]:
        oran = float(bnb_public_data.usdtry())
        satirlar = public_klines.fetch(_global(sembol), "1m", total=2)
        if not satirlar:
            return {"ok": False, "fiyat": None, "ts": None}
        return {"ok": True, "fiyat": float(satirlar[-1][4]) * oran,
                "ts": time.time()}
    return _cached(f"fiyat:{sembol}", uret)


def fiyat_serisi(sembol: str, *, interval: str = "1h",
                 total: int = 400) -> list[float]:
    """Olasılık/grafik için gerçek kapanış serisi (TRY)."""
    key = f"seri:{sembol}:{interval}:{total}"
    def uret() -> list[float]:
        oran = float(bnb_public_data.usdtry())
        satirlar = public_klines.fetch(_global(sembol), interval, total=total)
        return [float(r[4]) * oran for r in satirlar if float(r[4]) > 0]
    return _cached(key, uret)


def durum() -> dict[str, Any]:
    return {"ok": True, "sembol_sayisi": len(semboller()),
            "cache_ttl_sn": int(_CACHE_TTL), "order_sent": False,
            "verdict": "NO-GO", "live_allowed": False}
