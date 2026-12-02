"""Alpha bozunumu + causal EWMA vol hedefleme testleri — canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import alpha_decay as ad


def test_ic_and_half_life():
    rng = np.random.default_rng(11)
    n = 300
    # sinyal: gecikmeli momentum, ileri 1-3 barda zayiflanan etki
    r = rng.normal(0, 0.01, n)
    sig = np.zeros(n)
    for t in range(3, n):
        sig[t] = r[t - 1] + 0.4 * r[t - 2]
    ic = ad.ic_by_horizon(sig, r, max_h=8)
    assert ic["ok"] is True and len(ic["points"]) == 8
    hl = ad.signal_half_life(ic["points"])
    assert hl["ok"] is True and hl["half_life_bars"] > 0
    assert hl["live_allowed"] is False
    assert ad.signal_half_life([{"h": 1, "ic": -0.2}])["ok"] is False


def test_ewma_vol_target_causal():
    rng = np.random.default_rng(3)
    r = rng.normal(0, 0.01, 200)
    v = ad.ewma_vol_target(r, target_vol=0.008, span=60, cap=1.5)
    assert v["ok"] is True and len(v["weights"]) == 200
    assert all(v["weights"][i] == 1.0 for i in range(60))  # warm-up
    assert v["max_weight"] <= 1.5 + 1e-9
    assert v["min_weight"] >= 0.1 - 1e-9
    # dagitim degismezse agirlik sabit kalir (causal tutarlılık)
    flat = ad.ewma_vol_target(np.full(200, 0.01), target_vol=0.01, span=60)
    assert abs(flat["mean_weight"] - 1.0) < 1e-6
    assert ad.ewma_vol_target([0.1] * 5)["ok"] is False


def test_audit_never_go():
    rng = np.random.default_rng(5)
    r = rng.normal(0, 0.01, 200)
    sig = np.r_[0, r[:-1]]
    a = ad.audit(sig, r)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
