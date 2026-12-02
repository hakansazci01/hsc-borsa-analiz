"""VaR/CVaR testleri — risk ölçümü, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import var_cvar as vc


def test_historical_var_cvar():
    rng = np.random.default_rng(31)
    r = rng.normal(0, 0.01, 500)
    v = vc.historical_var(r, 0.95)
    c = vc.historical_cvar(r, 0.95)
    assert v["ok"] is True and c["ok"] is True
    assert c["cvar"] >= v["var"] > 0
    assert vc.historical_var([0.01] * 5)["ok"] is False


def test_parametric_var():
    rng = np.random.default_rng(4)
    r = rng.normal(0, 0.01, 300)
    p = vc.parametric_var(r, 0.95)
    h = vc.historical_var(r, 0.95)
    assert p["ok"] is True and p["var"] > 0
    assert abs(p["var"] - h["var"]) < 0.01
    assert vc.parametric_var(r, 0.96)["ok"] is False


def test_capital_adequacy():
    a = vc.capital_adequacy(506.0, 506.0, 0.05, tolerance=0.25)
    assert a["ok"] is True and a["adequate"] is True
    tight = vc.capital_adequacy(506.0, 506.0, 0.50, tolerance=0.25)
    assert tight["adequate"] is False
    assert vc.capital_adequacy(0, 1, 0.1)["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(9)
    r = rng.normal(0, 0.01, 400)
    a = vc.audit(r)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["cvar99"] >= a["var99"] > 0
    assert a["live_allowed"] is False
