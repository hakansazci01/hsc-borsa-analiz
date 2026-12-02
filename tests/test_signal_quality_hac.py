"""HAC sinyal kalitesi testleri — internet araştırması kaynaklı (canlı YOK)."""

from __future__ import annotations

import numpy as np

from ui import signal_quality_hac as h


def test_newey_west_detects_inflation():
    rng = np.random.default_rng(42)
    innov = rng.normal(0.02, 0.08, 252)
    ic = np.empty_like(innov)
    ic[0] = innov[0]
    for i in range(1, len(ic)):
        ic[i] = 0.5 * ic[i - 1] + innov[i]
    r = h.newey_west_stats(ic, label_horizon=5)
    assert r["ok"] is True and r["lags"] == 4
    assert r["t_naive"] > r["t_hac"]  # otokorelasyon naive t'i şişirir
    assert r["inflation"] > 1.0 and r["live_allowed"] is False


def test_newey_west_small_sample():
    assert h.newey_west_stats([1, 2, 3])["ok"] is False


def test_icir():
    x = list(np.sin(np.arange(100) / 5) * 0.1 + 0.02)
    r = h.icir(x)
    assert r["ok"] is True and "icir" in r
    assert h.icir([1] * 30)["ok"] is False


def test_block_bootstrap():
    x = list(np.sin(np.arange(100) / 5) * 0.1 + 0.02)
    r = h.block_bootstrap_ci(x, horizon=5, rounds=200)
    assert r["ok"] is True and r["low"] <= r["high"]
    assert r["live_allowed"] is False


def test_holm():
    r = h.holm_correction({"a": 0.01, "b": 0.04, "c": 0.03})
    assert r["ok"] is True and r["adjusted"]["a"] <= r["adjusted"]["c"]
    assert r["family_size"] == 3


def test_rolling_stability():
    x = [0.05] * 60
    r = h.rolling_ic_stability(x, window=20)
    assert r["ok"] is True and r["stable"] is True
