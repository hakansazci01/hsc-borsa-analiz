"""Veri katmanı retry + hata gözlemlenebilirliği (::ONAY28) — ağ YOK."""

from __future__ import annotations

import pandas as pd

from ui import tr_candles as tc


def _frame(n: int = 60) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=n, freq="4h")
    return pd.DataFrame({"Open": [100.0] * n, "High": [101.0] * n,
                         "Low": [99.0] * n, "Close": [100.5] * n,
                         "Volume": [1000.0] * n}, index=idx)


def test_one_retry_then_success(monkeypatch):
    tc.clear_cache()
    before = dict(tc.ERROR_COUNT)
    calls = [0]

    class Flaky:
        def __init__(self, symbol):
            pass

        def history(self, period, interval):
            calls[0] += 1
            if calls[0] == 1:
                raise ConnectionError("gecici ag hatasi")
            return _frame()

    import borsapy
    monkeypatch.setattr(borsapy, "Crypto", Flaky)
    f = tc.fetch("BTC_TRY", "4h", 60)
    assert f is not None and len(f) == 60
    assert calls[0] == 2  # 1 deneme + 1 retry
    assert tc.ERROR_COUNT["exception"] == before["exception"] + 1
    assert tc.LAST_ERROR and tc.LAST_ERROR["kind"] == "exception"


def test_empty_records_reason(monkeypatch):
    tc.clear_cache()
    before = dict(tc.ERROR_COUNT)

    class Empty:
        def __init__(self, symbol):
            pass

        def history(self, period, interval):
            return pd.DataFrame()

    import borsapy
    monkeypatch.setattr(borsapy, "Crypto", Empty)
    assert tc.fetch("BTC_TRY", "4h", 60) is None
    assert tc.ERROR_COUNT["empty"] == before["empty"] + 1
    assert tc.LAST_ERROR["kind"] == "empty"
