"""Meta ::DEV7 — backtest skor kartı testleri. NET sonrası, NO-GO, emir YOK."""
from __future__ import annotations

import math

from ui import backtest_scorecard as bs
from ui import grid_attribution as ga


def _data():
    n = 80
    c = [100.0 + math.sin(i / 5.0) * 2.0 + i * 0.05 for i in range(n)]
    h = [x * 1.01 for x in c]
    l = [x * 0.99 for x in c]
    er = ga.efficiency_ratio(c, 20)
    regs = ga.classify_regimes(er["er"])["regimes"] if er["ok"] else ["yatay"] * n
    return c, h, l, regs


def test_scorecard_no_go_and_benchmark(tmp_path, monkeypatch):
    monkeypatch.setattr(bs, "LEDGER_PATH", tmp_path / "runs.jsonl")
    c, h, l, regs = _data()
    r = bs.scorecard(c, h, l, regs)
    assert r["ok"] is True and r["verdict"] == "NO-GO"
    assert r["go"] is False and r["live_allowed"] is False
    assert r["hodl_net"] is not None and r["grid_net"] is not None
    assert isinstance(r["grid_beats_hodl"], bool)


def test_previous_run_comparison(tmp_path, monkeypatch):
    monkeypatch.setattr(bs, "LEDGER_PATH", tmp_path / "runs.jsonl")
    bs.record_run("old", grid_net=-9999.0, hodl_net=-20.0)
    c, h, l, regs = _data()
    r = bs.scorecard(c, h, l, regs)
    assert r["prior_grid_net"] == -9999.0
    assert r["delta_prior"] is not None and r["delta_prior"] > 0
    assert r["improved"] is True
    assert r["verdict"] == "NO-GO"  # iyileşme GO kanıtı değil
