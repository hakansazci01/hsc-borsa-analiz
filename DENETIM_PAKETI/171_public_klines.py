# -*- coding: utf-8 -*-
"""::DEV205 — Anahtarsız Binance public mum verisi, SAYFALAMALI.

Tek istek 1000 barla sınırlı; startTime ile ilerleyerek daha uzun
geçmiş toplanır. Veri gelmezse uydurma YOK, boş liste döner.
"""
from __future__ import annotations

import json
import time
import urllib.request
from typing import Any

BASE = "https://api.binance.com/api/v3/klines?symbol={sym}&interval={iv}&limit=1000"


def _get(url: str, timeout: int = 20) -> Any:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch(symbol: str, interval: str = "1h", total: int = 1000,
          fetch_json: Any = None, pause: float = 0.25) -> list[list[Any]]:
    """`total` kadar bar topla; istek başına en fazla 1000 bar."""
    getter = fetch_json or _get
    want = max(1, min(int(total), 20000))
    rows: list[list[Any]] = []
    end: int | None = None
    seen: set[int] = set()
    for _ in range((want // 1000) + 2):
        url = BASE.format(sym=str(symbol).upper(), iv=interval)
        if end is not None:
            url += f"&endTime={end}"
        try:
            page = getter(url)
        except Exception:
            break
        if not isinstance(page, list) or not page:
            break
        fresh = 0
        for row in page:
            ts = int(row[0])
            if ts in seen:
                continue
            seen.add(ts)
            rows.append(row)
            fresh += 1
        if fresh == 0:
            break
        first = int(page[0][0])
        if len(rows) >= want or first <= 0:
            break
        end = first - 1  # daha ESKİ barları al; ileri değil geriye git
        if pause > 0:
            time.sleep(pause)
    # SAYFALAMA GERİYE GİTTİĞİ İÇİN en yeni `want` bar ALINIR.
    # Eski kod [:want] ile en ESKİ barları döndürüyordu (42 günlük gecikme).
    return sorted(rows, key=lambda r: int(r[0]))[-want:]
