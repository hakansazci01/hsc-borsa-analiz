# -*- coding: utf-8 -*-
"""::DEV200 — BNB açık veri adaptörü; uydurma veri YOK."""
from __future__ import annotations

from ui import bnb_public_data as bd


def test_converts_usdt_to_try_with_injected_fetch():
    def fake(url):
        if "frankfurter" in url:
            return {"rates": {"TRY": 50.0}}
        return [["t", "o", "h", "l", "10", "v"]] * 40

    prices, rate = bd.bnb_try_closes(
        limit=40, fetch=fake,
        klines_source=lambda *_a, **_k: [["t", "o", "h", "l", "10", "v"]] * 40)
    assert rate == 50.0 and len(prices) == 40
    assert all(p == 500.0 for p in prices)


def test_missing_fx_returns_empty_not_fake():
    def fake(url):
        if "frankfurter" in url:
            return {"rates": {}}
        return []

    prices, rate = bd.bnb_try_closes(fetch=fake)
    assert prices == [] and rate is None
