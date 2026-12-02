"""Çoklu enstrüman/zaman dilimi sağlamlık testleri — canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import robustness_matrix as rm


def test_matrix_structure_and_no_go(monkeypatch):
    """Gerçek ağ çağrısı yerine kontrollü veriyle 6 hücre."""
    import pandas as pd

    rng = np.random.default_rng(21)

    def fake_fetch(symbol, timeframe, bars):
        n = 200
        p = 100 + np.cumsum(rng.normal(0, 0.5, n))
        return pd.DataFrame({"Open": p, "High": p + 0.3, "Low": p - 0.3,
                             "Close": p, "Volume": np.ones(n) * 1000})

    from ui import tr_candles
    monkeypatch.setattr(tr_candles, "fetch", fake_fetch)
    m = rm.run_matrix(bars=200)
    assert m["ok"] is True and m["n_cells"] == 6
    assert m["any_go"] is False
    assert all(c["verdict"] == "NO-GO" for c in m["cells"])
    assert all(c["live_allowed"] is False for c in m["cells"])
    s = rm.summarize(m)
    assert s["ok"] is True and len(s["lines"]) == 6


def test_data_failure_is_no_go(monkeypatch):
    from ui import tr_candles
    monkeypatch.setattr(tr_candles, "fetch", lambda *a, **k: None)
    m = rm.run_matrix(symbols=("X_TRY",), timeframes=("1h",), bars=100)
    assert m["n_valid"] == 0 and m["any_go"] is False
    assert m["cells"][0]["verdict"] == "NO-GO"
    assert m["cells"][0]["go"] is False


def test_real_matrix_small():
    """Gerçek veriyle en az bir hücre NO-GO dönmeli (ağ yoksa atlanır)."""
    m = rm.run_matrix(symbols=("BTC_TRY",), timeframes=("4h",), bars=120)
    assert m["ok"] is True and m["n_cells"] == 1
    assert m["any_go"] is False
    c = m["cells"][0]
    assert c["verdict"] == "NO-GO" and c["live_allowed"] is False
