"""TCA / execution quality testleri — gözlem yapar, maliyet varsayımını değiştirmez."""

from __future__ import annotations

from ui import execution_quality as eq


def test_shortfall_buy_and_sell():
    assert eq.implementation_shortfall(100.0, 100.2, "buy") == 0.2
    assert eq.implementation_shortfall(100.0, 99.8, "sell") == 0.2
    assert eq.implementation_shortfall(100.0, 100.0) == 0.0
    assert eq.implementation_shortfall("x", 100.0) is None
    assert eq.implementation_shortfall(0, 100.0) is None


def test_summarize_fills_and_small_sample():
    assert eq.summarize_fills([])["reliable"] is False
    fills = [
        {"arrival": 100, "fill": 100.1, "side": "buy", "maker": True, "level": 1},
        {"arrival": 100, "fill": 99.9, "side": "sell", "maker": True, "level": 1},
        {"arrival": 100, "fill": None, "side": "buy", "maker": True, "level": 2},
    ]
    s = eq.summarize_fills(fills)
    assert s["n"] == 2 and s["reliable"] is False
    assert s["maker_fill_rate_pct"] == 66.6667
    assert s["by_level"] == {"1": 2, "2": 1}
    assert s["live_allowed"] is False


def test_reliable_sample_and_assumption_comparison():
    fills = [{"arrival": 100, "fill": 100.1 + i * 0.01, "side": "buy",
              "maker": i % 2 == 0} for i in range(35)]
    s = eq.summarize_fills(fills)
    assert s["reliable"] is True
    out = eq.compare_to_assumption(s, assumed_slippage_pct=0.1)
    assert out["auto_applied"] is False
    assert out["live_allowed"] is False
    assert out["ok"] is True
    assert eq.compare_to_assumption({}, 0.1)["ok"] is False
