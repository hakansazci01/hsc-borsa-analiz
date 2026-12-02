# -*- coding: utf-8 -*-
"""Zaman aralığı analizi salt-okunur görünümü (Meta ::DEV30)."""
from __future__ import annotations

from typing import Any

from ui import timeframe_analysis as ta


def snapshot(symbol: str = "BTC_TRY", limit: int = 100) -> dict[str, Any]:
    r = ta.analyze(symbol, limit=limit)
    return {k: r.get(k) for k in
            ("ok", "verdict", "live_allowed", "symbol", "rows",
             "best_interval", "worst_interval", "reason")}
