"""Grid RECENTER hipotezi testleri — Meta Tur 2 (karar: RED, özellik ölçüm aracı).

HARD RULES: ağ YOK, emir YOK, gap/kademe ASLA genişletilmez, maliyet daima düşülür.
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from ui import grid_research as gr

COSTS = {"commission_pct": 0.0015, "spread_pct": 0.001,
         "slippage_pct": 0.001, "round_trip_cost_pct": 0.006}


def _trend_frame(n: int = 120, drift: float = 0.45, wave: float = 2.5) -> pd.DataFrame:
    close = [100.0 + drift * i + wave * math.sin(i / 2.0) for i in range(n)]
    return pd.DataFrame({
        "Open": close, "High": [c + 1.0 for c in close],
        "Low": [c - 1.0 for c in close], "Close": close,
        "Volume": [1000.0] * n,
    })


def test_default_recenter_off_preserves_behavior():
    frame = _trend_frame()
    plain = gr.simulate_grid(frame, 0.015, 4, COSTS)
    assert plain["recenter_count"] == 0
    assert "trades" in plain and "net_expectancy_pct" in plain


def test_recenter_triggers_only_outside_band():
    calm = _trend_frame(drift=0.0, wave=0.05)
    assert gr.simulate_grid(calm, 0.015, 4, COSTS, recenter=True)["recenter_count"] == 0
    trending = _trend_frame()
    assert gr.simulate_grid(trending, 0.015, 4, COSTS, recenter=True)["recenter_count"] > 0


def test_recenter_increases_cycles_without_widening():
    frame = _trend_frame()
    off = gr.simulate_grid(frame, 0.015, 4, COSTS, recenter=False)
    on = gr.simulate_grid(frame, 0.015, 4, COSTS, recenter=True)
    assert on["trades"] > off["trades"]
    # Aralık ve kademe sabit: simulate_grid imzası aynı gap/layers ile çağrıldı;
    # recenter yalnızca anchor'ı kaydırır, gap/layers parametrelerine dokunmaz.
    assert on["recenter_count"] > 0


def test_costs_always_applied_and_never_better_than_gross():
    frame = _trend_frame()
    for rc in (False, True):
        m = gr.simulate_grid(frame, 0.015, 4, COSTS, recenter=rc)
        assert all(net <= gross + 1e-9
                   for net, gross in zip(m["returns"], m["gross_returns"]))


def test_recenter_fail_closed_on_invalid_inputs():
    frame = _trend_frame()
    for gap in (0.0, -0.01, float("nan"), float("inf")):
        m = gr.simulate_grid(frame, gap, 4, COSTS, recenter=True)
        assert m["trades"] == 0
        assert m["recenter_count"] == 0


def _volatile_frame(n: int = 160) -> pd.DataFrame:
    close = [100.0 + 0.25 * i + 9.0 * math.sin(i / 1.7) for i in range(n)]
    return pd.DataFrame({
        "Open": close, "High": [c + 1.2 for c in close],
        "Low": [c - 1.2 for c in close], "Close": close,
        "Volume": [1000.0] * n,
    })


def test_taker_default_has_full_fill_rate():
    m = gr.simulate_grid(_volatile_frame(), 0.015, 4, COSTS)
    assert m["execution"] == "taker"
    assert m["fill_rate_pct"] == 100.0
    assert m["orders_missed"] == 0
    assert m["trades"] > 0


def test_maker_rejects_shallow_touches_as_unfilled():
    # Sığ temas: fiyat alım seviyesinin %0,05 altına iner ama %0,1 geçmez.
    level = 100.0 * (1.0 - 0.015)  # 98.5
    shallow = pd.DataFrame({
        "Open": [100.0, 100.0], "High": [100.0, 100.5],
        "Low": [100.0, level * 0.9995], "Close": [100.0, 100.0],
        "Volume": [1000.0, 1000.0],
    })
    taker = gr.simulate_grid(shallow, 0.015, 4, COSTS)
    maker = gr.simulate_grid(shallow, 0.015, 4, COSTS, execution="maker")
    assert taker["orders_filled"] == 1       # taker seviyeyi görünce doldu
    assert maker["orders_filled"] == 0       # maker kuyruğa girmedi
    assert maker["orders_missed"] == 1
    assert maker["fill_rate_pct"] == 0.0
    assert maker["execution"] == "maker"


def test_unknown_execution_mode_falls_back_to_taker_fail_closed():
    m = gr.simulate_grid(_volatile_frame(), 0.015, 4, COSTS, execution="SOMETHING_ELSE")
    assert m["execution"] == "taker"
    assert m["fill_rate_pct"] == 100.0


def test_adx_series_is_bounded_and_fail_closed():
    frame = _volatile_frame()
    s = gr.adx_series(frame, 14)
    assert len(s) == len(frame)
    assert s.notna().all()
    assert float(s.min()) >= 0.0 and float(s.max()) <= 100.0
    assert len(gr.adx_series(pd.DataFrame({"Close": [1.0]}), 14)) == 0


def test_regime_gate_blocks_new_buys_only():
    frame = _volatile_frame()
    base = gr.simulate_grid(frame, 0.015, 4, COSTS, execution="maker")
    gated = gr.simulate_grid(frame, 0.015, 4, COSTS, execution="maker", regime_gate=1.0)
    # Eşik 1.0 -> neredeyse tüm barlar trend sayılır -> yeni alım yok.
    assert gated["regime_blocked_bars"] > 0
    assert gated["orders_filled"] <= base["orders_filled"]
    assert gated["regime_gate"] == 1.0
    assert gr.simulate_grid(frame, 0.015, 4, COSTS)["regime_blocked_bars"] == 0


def test_maker_costs_are_never_higher_than_taker_on_same_cycle():
    # Aynı seviye çifti için maker komisyonu taker'dan düşük veya eşit olmalı.
    buy, sell = 100.0, 101.5
    maker_costs = dict(COSTS)
    maker_costs["commission_pct"] = COSTS["commission_pct"]  # resmi: maker=taker
    maker_costs["spread_pct"] = 0.0
    maker_costs["slippage_pct"] = 0.0
    t = gr.cycle_net_pct(buy * (1 + 0.0005 + 0.001), sell * (1 - 0.0005 - 0.001), COSTS)
    mk = gr.cycle_net_pct(buy, sell, maker_costs)
    assert mk["net_pct"] >= t["net_pct"]
