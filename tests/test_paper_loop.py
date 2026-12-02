"""Paper forward döngü testleri — emir YOK, canlı YOK."""

from __future__ import annotations

import numpy as np

from ui import paper_loop as pl


def test_decision_causal():
    c = [100.0] * 20
    assert pl.decision(c)["action"] == "BEKLE"
    up = [100.0 + i for i in range(20)]
    assert pl.decision(up)["action"] == "AL"
    down = [120.0 - i for i in range(20)]
    assert pl.decision(down)["action"] == "SAT"
    assert pl.decision([1.0])["ok"] is False


def test_observe_and_read(tmp_path, monkeypatch):
    p = tmp_path / "obs.jsonl"
    monkeypatch.setattr(pl, "OBS_PATH", p)
    r = pl.observe("BTC_TRY", "4h", [100.0 + i for i in range(20)])
    assert r["ok"] is True and r["record"]["order_placed"] is False
    assert r["record"]["live_allowed"] is False
    obs = pl.read_observations()
    assert len(obs) == 1 and obs[0]["action"] == "AL"


def test_forward_audit_fail_closed():
    a = pl.forward_audit([])
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
    # 30 gözlem olsa bile edge_ready GO değilse yine NO-GO
    obs = [{"action": "AL"}] * 30
    assert pl.forward_audit(obs)["verdict"] == "NO-GO"


def test_run_live_step_real(monkeypatch, tmp_path):
    # AĞ YOK: veri katmanını offline fake'e bağla; test gerçek ağa bağlı olmasın.
    from tests import offline_fakes as fakes
    from ui import tr_candles

    def _offline_fetch(symbol, interval="15m", limit=100, **_):
        f = fakes.fake_ohlcv(symbol, interval, limit)
        return f.tail(max(1, int(limit)))

    monkeypatch.setattr(tr_candles, "fetch", _offline_fetch)
    monkeypatch.setattr(pl, "OBS_PATH", tmp_path / "obs.jsonl")
    r = pl.run_live_step("BTC_TRY", "4h")
    assert r["ok"] is True
    assert r["action"] in pl.ALLOWED
    assert r["live_allowed"] is False
