# -*- coding: utf-8 -*-
"""::DEV182 — net kâr hedefinden geriye doğru plan; gerçek emir YOK."""
from __future__ import annotations

from ui import net_kar_plani as nk


def test_plan_is_fee_after_net_and_no_go():
    p = nk.plan(100, 110, win_rate=0.5, avg_win_pct=4.0,
                avg_loss_pct=2.0, round_trip_cost_pct=0.5,
                risk_fraction=0.01, stop_distance_pct=2.0,
                min_sample=10)
    assert p["ok"] is True and p["ready"] is True
    assert p["target_return_pct"] == 10.0
    assert p["net_expectancy_pct"] == 0.5  # 2.0 - 1.0 - 0.5
    assert p["trades_needed"] == 20
    assert p["required_gross_edge_pct"] == 1.0
    assert p["position_size"] == 50.0
    assert p["verdict"] == "NO-GO" and p["go"] is False
    assert p["live_allowed"] is False and p["go_evidence_required"] is True


def test_negative_expectancy_never_proposes_trades():
    p = nk.plan(100, 110, win_rate=0.4, avg_win_pct=2.0,
                avg_loss_pct=2.0, round_trip_cost_pct=0.5)
    assert p["ready"] is False
    assert any("beklenti" in r for r in p["reasons"])
    assert p["trades_needed"] is None or p["trades_needed"] == 0


def test_risk_and_sample_limits_are_enforced():
    high = nk.plan(100, 110, win_rate=0.5, avg_win_pct=4.0,
                   avg_loss_pct=2.0, round_trip_cost_pct=0.5,
                   risk_fraction=0.05)
    assert high["ready"] is False and any("risk" in r for r in high["reasons"])
    tiny = nk.plan(100, 101, win_rate=0.5, avg_win_pct=4.0,
                   avg_loss_pct=2.0, round_trip_cost_pct=0.5)
    assert tiny["ready"] is False and any("örneklem" in r for r in tiny["reasons"])


def test_invalid_inputs_fail_closed():
    bad = nk.plan(0, 110, win_rate=1.5, avg_win_pct=float("nan"),
                  avg_loss_pct=2.0, round_trip_cost_pct=0.5)
    assert bad["ready"] is False and bad["reasons"]
    assert bad["verdict"] == "NO-GO" and bad["live_allowed"] is False


def test_plain_language_analysis():
    p = nk.plan(100, 110, win_rate=0.5, avg_win_pct=4.0,
                avg_loss_pct=2.0, round_trip_cost_pct=0.5,
                stop_distance_pct=2.0, min_sample=10)
    text = nk.analyze(p)
    assert text["verdict"] == "NO-GO" and "garantisi" in text["aciklama"]
    assert "20 işlem" in text["aciklama"]
    blocked = nk.analyze(nk.plan(0, 1, win_rate=0.5, avg_win_pct=1,
                                 avg_loss_pct=1, round_trip_cost_pct=0))
    assert "işlem açılmaz" in blocked["baslik"]
