"""Kontrat testleri: veri şeması ve gösterge çıktı sözleşmesi."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from borsa_bot.config import Config
from borsa_bot.data import NEEDED_COLUMNS
from borsa_bot.indicators import add_cross_flags, compute_indicators


ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden" / "THYAO_golden.csv"


def test_data_schema_contract() -> None:
    assert tuple(NEEDED_COLUMNS) == ("Open", "High", "Low", "Close", "Volume")


def test_golden_fixture_schema() -> None:
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    assert list(frame.columns) == list(NEEDED_COLUMNS)
    assert len(frame) > 150
    assert frame["Close"].min() > 0


def test_indicator_columns_contract() -> None:
    cfg = Config()
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    enriched = add_cross_flags(compute_indicators(frame, cfg.indicators))
    required = {
        "SMA_20", "SMA_50", "SMA_200", "EMA_12", "EMA_26", "RSI",
        "MACD", "MACD_Signal", "MACD_Hist", "BB_Upper", "BB_Lower",
        "Stoch_K", "OBV", "ATR", "VWAP", "Trend_Bullish", "OBV_Rising",
    }
    missing = required - set(enriched.columns)
    assert not missing, f"Eksik gösterge kolonları: {missing}"


def test_backtest_execution_and_net_metric_contract() -> None:
    """Tek yürütme motoru ve net maliyet metrikleri sözleşmesi (offline)."""
    from borsa_bot.backtest import run_backtest

    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    cfg = {
        "backtest": {},  # varsayılan: next_close
        "risk": {
            "initial_capital": 100_000.0, "position_size_pct": 0.1,
            "commission_pct": 0.0015, "slippage_pct": 0.0, "spread_pct": 0.001,
            "stop_loss_pct": 0.05, "take_profit_pct": 0.10, "max_positions": 5,
        },
    }
    result = run_backtest(frame, cfg, signals_override=["BUY"] * len(frame))
    assert result["execution"] == "next_close"
    for key in ("net_pnl", "total_net_pnl", "net_win_rate_pct", "net_winning_trades"):
        assert key in result, key

    entries = [t for t in result["trades"] if t["type"] == "ENTRY"]
    exits = [t for t in result["trades"] if t["type"] == "EXIT"]
    assert entries and exits
    assert entries[0]["bar_index"] == 1  # sinyal barı 0 -> dolum ertesi bar
    for trade in entries:
        assert {"date", "bar_index", "signal_index", "stop"} <= trade.keys()
    for trade in exits:
        assert {"date", "bar_index", "net_pnl", "net_pnl_pct"} <= trade.keys()

    # quant_lab geriye uyumlu 'ret'/'i' sözleşmesini korur.
    from ui import quant_lab

    lab = quant_lab.backtest(frame, "ema_cross", (9, 50), start_idx=0)
    assert isinstance(lab, list)
    assert all("ret" in t and "i" in t for t in lab)


def test_signal_details_contract() -> None:
    from borsa_bot.signals import generate_signal

    cfg = Config()
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    enriched = add_cross_flags(compute_indicators(frame, cfg.indicators))
    info = generate_signal(enriched, {
        "signal_weights": cfg.signal_weights,
        "signal_thresholds": cfg.signal_thresholds,
    })
    for key in ("score", "signal", "details", "last_close", "rsi"):
        assert key in info, key
