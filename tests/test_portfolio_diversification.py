"""Portföy çeşitlendirme testleri — risk aracı, alpha değil, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import portfolio_diversification as pdv


def test_log_returns_and_correlation():
    a = list(np.linspace(100, 120, 100))
    b = list(np.linspace(50, 60, 100))
    assert len(pdv.log_returns(a)) == 99
    c = pdv.rolling_correlation(pdv.log_returns(a), pdv.log_returns(b), 40)
    assert c["ok"] is True and c["latest"] is not None
    assert pdv.rolling_correlation([1, 2], [1, 2], 40)["ok"] is False


def test_portfolio_vol_and_break():
    low = pdv.portfolio_vol(0.02, 0.02, 0.2)
    high = pdv.portfolio_vol(0.02, 0.02, 0.999)
    assert low["ok"] is True and high["ok"] is True
    assert high["vol"] > low["vol"]
    assert low["benefit"] is True
    assert high["diversification_ratio"] is not None
    assert high["diversification_ratio"] <= 1.001  # krizde fayda ~0'a iner
    brk = pdv.correlation_break(0.02, 0.02, 0.2)
    assert brk["vol_increase_pct"] > 0
    assert pdv.portfolio_vol(-1, 0.02, 0.2)["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(23)
    a = 100 + np.cumsum(rng.normal(0, 0.5, 200))
    b = 50 + np.cumsum(rng.normal(0, 0.4, 200))
    r = pdv.audit(a, b)
    assert r["verdict"] == "NO-GO" and r["go"] is False
    assert r["live_allowed"] is False
