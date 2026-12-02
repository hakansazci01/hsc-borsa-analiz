"""MUST-HAVE Bölüm 9 — Backtest doğruluğu KABUL TESTLERİ (tamamen çevrimdışı).

Tüm veri sentetiktir; ağ, emir, secret veya canlı state kullanılmaz.
Kapsam: NET metrikler, gerçek tarihler, walk-forward/OOS kilidi, look-ahead
engeli, quant_lab tek motor delegasyonu ve asla otomatik onay vermeme.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

from borsa_bot.backtest import run_backtest, run_walk_forward, walk_forward_folds


def _frame(closes: list[float], start: str = "2024-01-01") -> pd.DataFrame:
    """Küçük, deterministik OHLCV çerçevesi — GERÇEK DatetimeIndex."""
    close = np.asarray(closes, dtype=float)
    idx = pd.bdate_range(start, periods=len(close))
    return pd.DataFrame(
        {
            "Open": np.concatenate(([close[0]], close[:-1])),
            "High": close * 1.002,
            "Low": close * 0.998,
            "Close": close,
            "Volume": np.full(len(close), 1_000_000.0),
        },
        index=idx,
    )


def _cfg(**risk_overrides: Any) -> dict[str, Any]:
    risk: dict[str, Any] = {
        "initial_capital": 100_000.0,
        "position_size_pct": 0.5,
        "commission_pct": 0.001,
        "slippage_pct": 0.0,
        "spread_pct": 0.0,
        "stop_loss_pct": 0.0,   # koruma yok: testler saf fiyat/getiri izole eder
        "take_profit_pct": 0.0,
        "max_positions": 1,
    }
    risk.update(risk_overrides)
    return {"backtest": {}, "risk": risk}


def _sigs(n: int, buys: tuple[int, ...] = (), sells: tuple[int, ...] = ()) -> list[str]:
    out = ["NEUTRAL"] * n
    for i in buys:
        out[i] = "BUY"
    for i in sells:
        out[i] = "SELL"
    return out


REQUIRED_ACCURACY_KEYS = (
    "net_return_pct", "buy_hold_return_pct", "net_vs_buy_hold_pct",
    "max_drawdown_pct", "max_daily_loss_pct", "daily_loss_pct",
    "worst_day_date", "trade_count", "total_trades", "net_profit_factor",
    "net_win_rate_pct", "net_expectancy_pct", "net_expectancy",
    "total_commission", "slippage_assumption_pct", "spread_pct",
    "worst_5_trades", "longest_loss_streak",
    "walk_forward_verified", "oos_params_locked", "live_approved",
    "live_approval_reason", "warnings",
)
LEGACY_KEYS = (
    "final_equity", "total_return_pct", "cagr_pct", "win_rate_pct",
    "net_pnl", "total_net_pnl", "winning_trades", "net_winning_trades",
    "execution", "sharpe_ratio", "sortino_ratio", "calmar_ratio",
    "trades", "equity_curve", "dates", "guard_snapshot",
)


# ---------------------------------------------------------------- 1) METRİK SÖZLEŞMESİ + GERÇEK TARİHLER
def test_accuracy_keys_and_real_datetime_dates() -> None:
    frame = _frame([100, 100, 101, 103, 105, 104, 106, 108])
    result = run_backtest(frame, _cfg(), signals_override=_sigs(8, buys=(0,)))

    for key in REQUIRED_ACCURACY_KEYS + LEGACY_KEYS:
        assert key in result, f"eksik metrik: {key}"

    # Buy & hold gerçek ilk/son kapanıştan, satır numarasından DEĞİL.
    expected_bh = (float(frame["Close"].iloc[-1]) / float(frame["Close"].iloc[0]) - 1) * 100
    assert result["buy_hold_return_pct"] == pytest.approx(expected_bh, abs=0.01)
    assert result["buy_hold_start_date"] == str(frame.index[0])
    assert result["buy_hold_end_date"] == str(frame.index[-1])
    assert result["net_vs_buy_hold_pct"] == pytest.approx(
        result["net_return_pct"] - result["buy_hold_return_pct"], abs=0.01
    )

    real_dates = {str(d) for d in frame.index}
    assert set(result["dates"]) <= real_dates
    assert result["worst_day_date"] in real_dates
    for trade in result["worst_5_trades"]:
        assert trade["date"] in real_dates
        assert {"date", "net_pnl", "net_pnl_pct", "pnl_pct", "reason"} <= trade.keys()


# ---------------------------------------------------------------- 2) NET KAZANAN TANIMI
def test_gross_winner_with_negative_net_is_not_a_winner() -> None:
    # 1. barda al, 4. barda sat: brüt +%1. Komisyon %2 (tek yön) -> NET negatif.
    frame = _frame([100, 100, 100, 101, 101, 101, 101, 101])
    result = run_backtest(
        frame, _cfg(commission_pct=0.02),
        signals_override=_sigs(8, buys=(0,), sells=(3,)),
    )
    exits = [t for t in result["trades"] if t["type"] == "EXIT"]
    assert len(exits) == 1
    assert exits[0]["pnl_pct"] > 0, "brüt kazanç pozitif olmalı"
    assert exits[0]["net_pnl_pct"] < 0, "komisyon sonrası net negatif olmalı"

    assert result["winning_trades"] == 1          # geriye uyumlu BRÜT alan
    assert result["net_winning_trades"] == 0      # NET kazanan YOK
    assert result["net_win_rate_pct"] == 0.0
    assert result["net_profit_factor"] == 0.0
    assert result["net_expectancy_pct"] < 0
    assert result["net_expectancy"] < 0
    assert result["live_approved"] is False


# ---------------------------------------------------------------- 3) NET K/Z / BEKLENTİ HESABI
def test_net_profit_factor_and_expectancy_use_net_amounts() -> None:
    closes = [100, 100, 100, 100, 110, 110, 110, 110, 110, 95,
              95, 95, 95, 95, 90, 90, 90, 90, 90, 95, 95, 95]
    frame = _frame(closes)
    result = run_backtest(
        frame, _cfg(),
        signals_override=_sigs(len(closes), buys=(0, 5, 10, 15),
                               sells=(3, 8, 13, 18)),
    )
    exits = [t for t in result["trades"] if t["type"] == "EXIT"]
    assert len(exits) == 4
    nets = [float(t["net_pnl"]) for t in exits]
    pcts = [float(t["net_pnl_pct"]) for t in exits]
    wins = sum(v for v in nets if v > 0)
    losses = abs(sum(v for v in nets if v < 0))
    assert result["net_profit_factor"] == pytest.approx(wins / losses, abs=1e-3)
    assert result["net_expectancy_pct"] == pytest.approx(float(np.mean(pcts)), abs=0.01)
    assert result["net_expectancy"] == pytest.approx(float(np.mean(nets)), abs=0.01)
    assert result["net_pnl"] == pytest.approx(sum(nets), abs=0.01)
    assert result["total_commission"] > 0, "komisyon defteri tutulmalı"


# ---------------------------------------------------------------- 4) TEK PENCERE UYARISI
def test_single_window_backtest_is_not_walk_forward_verified() -> None:
    frame = _frame([100 + i for i in range(10)])
    result = run_backtest(frame, _cfg(), signals_override=_sigs(10, buys=(0,)))
    assert result["walk_forward_verified"] is False
    assert result["walk_forward_folds"] == 0
    assert result["oos_params_locked"] is False
    assert any("walk-forward" in w.lower() for w in result["warnings"])
    assert any("OOS" in w for w in result["warnings"])


# ---------------------------------------------------------------- 5) GERÇEK WALK-FORWARD
def _long_frame(periods: int = 600) -> pd.DataFrame:
    from borsa_bot.config import Config
    from tests import synthetic_fixture

    raw = synthetic_fixture.make_market_frame(periods=periods)
    return synthetic_fixture.enriched(raw, Config().indicators)


def test_walk_forward_uses_real_folds_and_locked_params() -> None:
    frame = _long_frame()
    result = run_walk_forward(
        frame, _cfg(), windows=4, purge_bars=5, embargo_bars=2,
        min_train=30, min_test=20,
    )
    assert result["walk_forward_verified"] is True
    assert result["walk_forward_folds"] >= 2
    assert result["oos_params_locked"] is True
    assert len(result["fold_results"]) == result["walk_forward_folds"]
    assert len(result["fold_params"]) == result["walk_forward_folds"]
    for row in result["fold_params"]:
        assert row["train_fp"] == row["test_fp"] == result["params_fingerprint"]
    real_dates = {str(d) for d in frame.index}
    assert set(result["dates"]) <= real_dates
    assert result["live_approved"] is False


def test_walk_forward_fails_closed_on_insufficient_data() -> None:
    frame = _frame([100 + i for i in range(40)])
    assert walk_forward_folds(40, windows=4, purge_bars=90) == []
    result = run_walk_forward(frame, _cfg(), windows=4, purge_bars=90)
    assert result["walk_forward_verified"] is False
    assert result["walk_forward_folds"] == 0
    assert any("en az 2" in w for w in result["warnings"])


# ---------------------------------------------------------------- 6) LOOK-AHEAD ENGELİ
def test_future_only_signal_creates_zero_false_trades() -> None:
    closes = [100, 101, 100, 102, 101, 103, 102, 104, 103, 105,
              104, 106, 105, 107, 106, 108]
    frame = _frame(closes)
    future = frame["Close"].shift(-1) > frame["Close"]  # i+1'i okuyan gösterge
    override = ["BUY" if bool(v) else "NEUTRAL" for v in future.fillna(False)]

    # Koruma olmadan aynı override GERÇEKTEN işlem açıyor (sahte sinyal kanıtı).
    naive = run_backtest(frame, _cfg(), signals_override=override)
    assert naive["total_trades"] > 0

    # Aynı fikrin nedensel (causal) uygulaması: son barda shift(-1) NaN -> False.
    def causal_source(prefix: pd.DataFrame, k: int) -> str:
        s = prefix["Close"]
        rising = s.shift(-1) > s
        return "BUY" if bool(rising.iloc[-1]) else "NEUTRAL"

    guarded = run_backtest(
        frame, _cfg(), signals_override=override, signal_source_fn=causal_source
    )
    assert guarded["look_ahead_checked"] is True
    assert guarded["look_ahead_violations"] > 0
    assert guarded["total_trades"] == 0, "geleceğe bakan sinyal işlem açmamalı"
    assert any("ileriye dönük" in w for w in guarded["warnings"])


# ---------------------------------------------------------------- 7) OOS: TESTTE YENİDEN AYAR YOK
def test_oos_params_never_retuned_on_test_data() -> None:
    frame = _long_frame()
    cfg = _cfg()
    changed_test = frame.copy()
    # Son fold'un test bölgesini (son %10) boz: parametreler değişmemeli.
    changed_test.iloc[int(len(changed_test) * 0.9):, changed_test.columns.get_loc("Close")] *= 1.05

    a = run_walk_forward(frame, cfg, windows=4, purge_bars=5, embargo_bars=2,
                         min_train=30, min_test=20)
    b = run_walk_forward(changed_test, cfg, windows=4, purge_bars=5, embargo_bars=2,
                         min_train=30, min_test=20)
    assert a["walk_forward_verified"] and b["walk_forward_verified"]
    assert a["params_fingerprint"] == b["params_fingerprint"]
    assert a["fold_params"] == b["fold_params"], "test verisi parametreleri değiştirdi"
    assert a["oos_params_locked"] is True and b["oos_params_locked"] is True


# ---------------------------------------------------------------- 8) TEK MOTOR DELEGASYONU
def test_quant_lab_and_validation_share_single_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    import borsa_bot.backtest as engine
    from ui import quant_lab
    from ui import validation

    # validation doğrudan aynı fonksiyon nesnesini kullanıyor (ikinci motor yok).
    assert validation.run_backtest is engine.run_backtest

    frame = _frame([100 + 2 * i + (i % 3) for i in range(30)])
    calls: list[int] = []
    original = engine.run_backtest

    def spy(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(engine, "run_backtest", spy)
    trades = quant_lab.backtest(frame, "ema_cross", (9, 20), start_idx=0)
    assert calls, "quant_lab motoru tek yürütme katmanına devretmeli"
    assert isinstance(trades, list)
    assert trades.walk_forward_verified is False
    assert trades.engine_summary is not None
    assert trades.oos_params_locked is False
    for t in trades:
        assert {"ret", "i", "net_pnl_pct", "engine_net_pnl_pct"} <= t.keys()
        assert t["ret"] == pytest.approx(float(t["engine_net_pnl_pct"]) / 100.0)

    # research() API'si korundu.
    assert callable(quant_lab.research)


# ---------------------------------------------------------------- 9) ASLA OTOMATİK ONAY
def test_positive_net_expectancy_still_never_auto_approved() -> None:
    frame = _frame([100 + i for i in range(12)])
    result = run_backtest(frame, _cfg(), signals_override=_sigs(12, buys=(0,)))
    assert result["net_expectancy_pct"] > 0
    assert result["live_approved"] is False
    assert "otomatik canlı onay YOK" in result["live_approval_reason"]


# ---------------------------------------------------------------- 10) KAYIP SERİSİ / EN KÖTÜ 5
def test_longest_loss_streak_and_worst_five_trades() -> None:
    closes = [100, 100, 100, 100, 110, 110, 110, 110, 110, 95,
              95, 95, 95, 95, 90, 90, 90, 90, 90, 95, 95, 95]
    frame = _frame(closes)
    result = run_backtest(
        frame, _cfg(),
        signals_override=_sigs(len(closes), buys=(0, 5, 10, 15),
                               sells=(3, 8, 13, 18)),
    )
    assert result["trade_count"] == 4
    assert result["longest_loss_streak"] == 2
    worst = result["worst_5_trades"]
    assert len(worst) <= 5
    pnls = [t["net_pnl"] for t in worst]
    assert pnls == sorted(pnls), "en kötü işlemler artan net K/Z sırasında olmalı"
    assert all(t["date"] in {str(d) for d in frame.index} for t in worst)
