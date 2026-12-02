# -*- coding: utf-8 -*-
"""::DEV205 — sayfalı açık veri; uydurma YOK."""
from __future__ import annotations

from ui import public_klines as pk


def test_pagination_deduplicates_and_sorts():
    calls = []

    def fake(url):
        calls.append(url)
        if "endTime" not in url:
            return [[3000, "o", "h", "l", "3", "v"],
                    [2000, "o", "h", "l", "2", "v"]]
        return [[1000, "o", "h", "l", "1", "v"]]

    rows = pk.fetch("BNBUSDT", total=3, fetch_json=fake, pause=0)
    assert [int(r[0]) for r in rows] == [1000, 2000, 3000]
    assert len(calls) >= 2


def test_missing_data_returns_empty():
    assert pk.fetch("YOK", total=1000, fetch_json=lambda _u: [], pause=0) == []
