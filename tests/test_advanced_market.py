"""Gelişmiş piyasa analizi testleri — Meta onaylı 5 öncelik."""

from __future__ import annotations

import numpy as np

from ui import advanced_market as a


def test_parkinson():
    h = [100 + 2 * (i % 3) for i in range(60)]
    l = [99 - (i % 2) for i in range(60)]
    r = a.parkinson_vol(h, l)
    assert r["ok"] is True and r["parkinson_vol"] > 0
    assert r["live_allowed"] is False
    assert a.parkinson_vol([1], [1])["ok"] is False


def test_hysteresis():
    r = a.regime_hysteresis("DEVAM", "0.8")
    assert r["to"] == "DURAKLAT" and r["changed"] is True
    back = a.regime_hysteresis("DURAKLAT", "0.3", streak=3)
    assert back["to"] == "DEVAM"
    no = a.regime_hysteresis("DURAKLAT", "0.3", streak=1)
    assert no["to"] == "DURAKLAT"  # onay yoksa donmez


def test_cadence():
    r = a.poll_cadence(5)
    assert r["realistic_min"] == 15 and r["requested_min"] == 5
    assert a.poll_cadence(0)["ok"] is False


def test_hmm_bic():
    rng = np.random.default_rng(42)
    x = rng.normal(0, 1, (60, 3))
    r = a.hmm_regime_bic(x)
    assert r["ok"] is True and r["best_k"] in (2, 3, 4)
    assert a.hmm_regime_bic([[1]])["ok"] is False


def test_bocpd():
    x = [0.0] * 30 + [5.0] * 10
    r = a.bocpd_alarm(x)
    assert r["ok"] is True and r["alarm"] is True
    assert a.bocpd_alarm([0] * 5)["ok"] is False
