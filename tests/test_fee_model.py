"""Tek maliyet kaynağı testleri — regresyonsuz, fail-closed, canlı YOK."""

from __future__ import annotations

import pytest

from ui import fee_model as fm


def test_defaults_match_legacy_behavior():
    m = fm.from_config(None)
    assert m["commission_pct"] == 0.0015
    assert m["spread_pct"] == 0.0010
    assert m["slippage_pct"] == 0.0010
    assert m["round_trip_taker_pct"] == 0.006
    assert m["maker_commission_pct"] == 0.0010
    assert m["round_trip_maker_pct"] == 0.004
    assert m["valid"] == 1.0


def test_config_override_and_maker_lower_than_taker():
    # P0-69: maker oranı config'ten okunur; maker tur < taker tur.
    cfg = {"risk": {"commission_pct": 0.002, "maker_commission_pct": 0.001,
                    "spread_pct": 0.001, "slippage_pct": 0.001}}
    m = fm.from_config(cfg)
    assert m["round_trip_taker_pct"] == 0.007
    assert m["round_trip_maker_pct"] == 0.004
    taker = fm.cost_for("taker", cfg)
    maker = fm.cost_for("maker", cfg)
    assert maker["commission_pct"] == 0.001
    assert maker["commission_pct"] < taker["commission_pct"]
    assert maker["spread_pct"] == 0.0
    assert maker["round_trip_pct"] < taker["round_trip_pct"]


def test_maker_zero_keeps_old_behavior():
    # maker=0 → eski davranış: maker komisyonu = taker.
    cfg = {"risk": {"commission_pct": 0.002, "maker_commission_pct": 0,
                    "spread_pct": 0.001, "slippage_pct": 0.001}}
    m = fm.from_config(cfg)
    assert m["maker_commission_pct"] == 0.002
    assert m["round_trip_maker_pct"] == 0.006  # 2*0.002 + 2*0.001, spread yok


@pytest.mark.parametrize("bad", [-0.1, "abc", float("nan"), float("inf"), True])
def test_invalid_value_falls_back_and_marks_invalid(bad):
    m = fm.from_config({"risk": {"commission_pct": bad}})
    assert m["commission_pct"] == 0.0015
    assert m["valid"] == 0.0


def test_tax_and_financing_are_counted_once_per_side():
    """::DEV183 — vergi iki kez, finansman bir kez; spread bir kez."""
    cfg = {"risk": {"tax_pct": 0.001, "financing_pct": 0.0002}}
    m = fm.from_config(cfg)
    assert m["round_trip_taker_pct"] == pytest.approx(0.0082)
    assert fm.cost_for("taker", cfg)["tax_pct"] == 0.001
    assert fm.cost_for("taker", cfg)["financing_pct"] == 0.0002


def test_gap_floor_and_net_try():
    assert fm.gap_floor_pct("taker", None) == 0.006
    assert fm.gap_floor_pct("maker", None) == 0.004  # 4 x maker komisyon 0.0010
    assert fm.gap_floor_pct("maker", None) < fm.gap_floor_pct("taker", None)
    net = fm.net_try(100.0, 1.0, "taker", None)
    assert net == pytest.approx(100.0 * (1.0 - 0.6) / 100.0)
    assert fm.net_try("bad", 1.0) == 0.0


def test_worth_it_rejects_gross_only():
    # Brüt %0,5 < maliyet %0,6 -> net negatif -> red.
    out = fm.worth_it(100.0, 0.5)
    assert out["net_try"] < 0
    assert out["ok"] is False
    assert out["live_allowed"] is False
    out2 = fm.worth_it(100.0, 2.0)
    assert out2["ok"] is True
