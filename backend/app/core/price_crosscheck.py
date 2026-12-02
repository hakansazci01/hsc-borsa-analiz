# -*- coding: utf-8 -*-
"""Çapraz fiyat doğrulama salt-okunur görünümü (Meta ::DEV26)."""
from __future__ import annotations

import json
import math
import urllib.request
from typing import Any

BASE = "https://www.binance.tr"


def secondary(symbol: str) -> float | None:
    ticker = str(symbol).upper().replace("-", "").replace("_", "")
    try:
        with urllib.request.urlopen(
                f"{BASE}/api/v3/ticker/price?symbol={ticker}", timeout=5) as r:
            data = json.loads(r.read().decode("utf-8"))
        price = float(data.get("price", 0))
        return price if math.isfinite(price) and price > 0 else None
    except Exception:
        return None


def snapshot(symbol: str = "BTC_TRY") -> dict[str, Any]:
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "symbol": str(symbol).upper(), "secondary_source": "binance.tr ticker",
            "secondary_price": secondary(symbol),
            "reason": "salt okuma, emir YOK"}
