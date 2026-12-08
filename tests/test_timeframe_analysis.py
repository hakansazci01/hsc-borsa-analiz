"""Meta ::DEV30 — çoklu zaman aralığı testleri. Ağ YOK, NO-GO."""
from __future__ import annotations

import math

import pandas as pd

from ui import timeframe_analysis as tfa


def _frame():
    n = 60
    c = [100.0 + math.sin(i / 6.0) * 2 + i * 0.04 for i in range(n)]
    return pd.DataFrame({"Close": c, "High": [v * 1.01 for v in c],
                         "Low": [v * 0.99 for v in c]})


def test_timeframes_with_fake_fetcher():
    r = tfa.analyze("BTC_TRY", fetcher=lambda *_a: _frame())
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False
    assert [x["interval"] for x in r["rows"]] == list(tfa.INTERVALS)
    assert all(x["ok"] for x in r["rows"])
    assert r["best_interval"] in tfa.INTERVALS


def test_fail_closed_and_endpoint():
    bad = tfa.analyze("BTC_TRY", fetcher=lambda *_a: None)
    assert bad["ok"] is False and all(not x["ok"] for x in bad["rows"])

    def boom(*_a):
        raise RuntimeError("network")

    assert tfa.analyze("BTC_TRY", fetcher=boom)["ok"] is False
    assert tfa.audit()["verdict"] == "NO-GO"

    from fastapi.testclient import TestClient

    import ui.timeframe_analysis as uitf
    from backend.app.main import app

    original = uitf.tr_candles.fetch
    uitf.tr_candles.fetch = lambda *_a: _frame()
    try:
        with TestClient(app) as c:
            resp = c.get("/timeframes?symbol=ETH_TRY")
    finally:
        uitf.tr_candles.fetch = original
    assert resp.status_code == 200 and resp.json()["ok"] is True
    assert resp.json()["live_allowed"] is False
