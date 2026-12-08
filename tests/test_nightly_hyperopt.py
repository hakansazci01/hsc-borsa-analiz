"""GECE HIPERPARAMETRE TARAMASI — öneri-only, config'e yazmaz, emir yok."""
from __future__ import annotations

import json
import math

from ui import auth
from ui import nightly_hyperopt as nh


def _series(n: int = 600) -> dict[str, list[float]]:
    out = {}
    for j, sym in enumerate(("BTCUSDT", "ETHUSDT", "SOLUSDT")):
        vals = []
        for i in range(n):
            vals.append(100.0 * (j + 1) + 8.0 * math.sin(i / 37.0 + j) + i * 0.01)
        out[sym] = vals
    return out


def test_evaluate_variants_ranked():
    combos = (
        {"ad": "a", "entry_p": 0.56, "down_p": 0.49, "trail_atr": 2.0,
         "slices": 3, "top_k": 3},
        {"ad": "b", "entry_p": 0.52, "down_p": 0.51, "trail_atr": 1.5,
         "slices": 5, "top_k": 5},
    )
    ranked = nh.evaluate_variants(_series(), combos=combos, cost_pct=0.25)
    assert len(ranked) == 2
    nets = [r["net_pct"] for r in ranked if r["net_pct"] is not None]
    assert nets == sorted(nets, reverse=True)
    for r in ranked:
        assert r["verdict"] == "NO-GO"
        assert "entry_p" in r["params"]


def test_run_nightly_writes_proposal_only(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(nh, "fetch_series", lambda bars=800, fetcher=None: _series(500))
    rep = nh.run_nightly(write=True)
    assert rep["verdict"] == "ONERI"
    assert rep["live_allowed"] is False
    assert rep["best"] is not None
    state = tmp_path / "hyperopt_state.json"
    assert state.exists()
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert saved["best"]["ad"] == rep["best"]["ad"]
    assert nh.last_report()["verdict"] == "ONERI"


def test_default_combos_bounded():
    assert 4 <= len(nh.DEFAULT_COMBOS) <= 12
    for c in nh.DEFAULT_COMBOS:
        assert 0.4 < c["entry_p"] < 0.8
        assert 1.0 <= c["trail_atr"] <= 4.0
