# -*- coding: utf-8 -*-
"""::DEV200 — BNB için anahtarsız gerçek veri (Binance public + USD/TRY).

borsapy BNB'yi desteklemediği için açık endpoint'ler kullanılır.
Veri gelmezse uydurma YOK, `None` döner (fail-closed).

::DEV — KUR KAYNAĞI (ölçüldü 01.12.2026): frankfurter günlük ECB kuru
verir (50.812) ve yalnızca iş günü bir kez güncellenir; borsanın kendi
USDTTRY kuru 50.710 idi. Aradaki %0.20 sapma doğrudan her TRY fiyatına
biniyordu. Artık önce Binance'in canlı USDTTRY kuru, sonra frankfurter,
en son Yahoo USDTRY=X denenir. Günlük kur yedeği korunur.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Any

KLINES = "https://api.binance.com/api/v3/klines?symbol=BNBUSDT&interval={iv}&limit={n}"
FX = "https://api.frankfurter.app/latest?from=USD&to=TRY"
FX_LIVE = "https://api.binance.com/api/v3/ticker/price?symbol=USDTTRY"
FX_YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/USDTRY=X?interval=1d&range=1d"
_FX_CACHE: dict[str, tuple[float, float]] = {}
_FX_TTL_SEC = 60.0


def _get(url: str, timeout: int = 20) -> Any:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _canli_kur(getter: Any) -> float | None:
    """Binance'in kendi USDTTRY kuru — borsanın fiilen kullandığı oran."""
    try:
        data = getter(FX_LIVE)
        rate = float((data or {}).get("price"))
        return rate if rate > 0 else None
    except Exception:
        return None


def _gunluk_kur(getter: Any) -> float | None:
    try:
        data = getter(FX)
        rate = float((data.get("rates") or {}).get("TRY"))
        return rate if rate > 0 else None
    except Exception:
        return None


def _yahoo_kur(getter: Any) -> float | None:
    try:
        data = getter(FX_YAHOO)
        meta = ((data.get("chart") or {}).get("result") or [{}])[0].get("meta") or {}
        rate = float(meta.get("regularMarketPrice"))
        return rate if rate > 0 else None
    except Exception:
        return None


def usdtry(fetch: Any = None) -> float | None:
    """USD/TRY kuru: canlı borsa kuru → günlük ECB → Yahoo (yedekli).

    `fetch` enjekte edilirse (test/eski çağrı) yalnızca günlük kaynak
    kullanılır; böylece birim testleri ağa çıkmaz.
    """
    if fetch is not None:
        return _gunluk_kur(fetch)
    import time

    hit = _FX_CACHE.get("usdtry")
    if hit and time.time() - hit[0] < _FX_TTL_SEC:
        return hit[1]
    for reader in (_canli_kur, _gunluk_kur, _yahoo_kur):
        rate = reader(_get)
        if rate:
            _FX_CACHE["usdtry"] = (time.time(), rate)
            return rate
    return None


def bnb_try_closes(interval: str = "1h", limit: int = 1000,
                   fetch: Any = None,
                   klines_source: Any = None) -> tuple[list[float], float | None]:
    """BNB/USDT kapanışlarını USD/TRY ile çarpıp TL serisi döndürür.

    `klines_source` varsayılan olarak sayfalı public kaynaktır; böylece
    1000 bar sınırı aşılabilir.
    """
    rate = usdtry(fetch)
    if rate is None:
        return [], None
    try:
        if klines_source is not None:
            rows = klines_source("BNBUSDT", interval, int(limit))
        else:
            from ui import public_klines

            rows = public_klines.fetch("BNBUSDT", interval, int(limit))
        closes = [float(row[4]) for row in rows if float(row[4]) > 0]
    except Exception:
        return [], rate
    return [c * rate for c in closes], rate
