"""Veri bütünlüğü testleri — canlı YOK."""

from __future__ import annotations

import pandas as pd

from ui import data_integrity as di


def _frame(n=50) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=n, freq="4h")
    return pd.DataFrame({
        "Open": [100 + i for i in range(n)],
        "High": [101 + i for i in range(n)],
        "Low": [99 + i for i in range(n)],
        "Close": [100.5 + i for i in range(n)],
        "Volume": [1000.0] * n,
    }, index=idx)


def test_clean_frame():
    r = di.check_frame(_frame(), "BTC_TRY", "4h")
    assert r["ok"] is True and r["clean"] is True
    assert r["duplicates"] == 0 and r["nonmonotonic"] == 0


def test_duplicate_and_bad_ohlc():
    f = _frame()
    dup = pd.concat([f.iloc[:2], f])
    r = di.check_frame(dup, "BTC_TRY", "4h")
    assert r["duplicates"] >= 2 and r["clean"] is False
    bad = _frame()
    bad.loc[bad.index[3], "High"] = 1  # High < Close
    r2 = di.check_frame(bad, "BTC_TRY", "4h")
    assert r2["ohlc_errors"] >= 1 and r2["clean"] is False


def test_missing_and_audit():
    assert di.check_frame(None)["ok"] is False
    assert di.check_frame(_frame()[["Open"]])["ok"] is False
    a = di.audit("BTC_TRY", "4h", 120)
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False
