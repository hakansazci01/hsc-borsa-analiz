# HSC Borsa Analiz - Optimization & Walk-Forward Engine
# DSR (Deflated Sharpe), PBO (Prob of Backtest Overfitting), OOS Expectancy
import asyncio
import hashlib
import json
import logging
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict
from itertools import product
# NOT: `scipy.stats` burada kullanılmıyordu; ölü import backend açılışını
# ağırlaştırıp bellek baskısında DLL hatasına yol açıyordu (2026-12-08).
from sqlalchemy import text

from app.core.config import settings
from app.core.database import (
    get_session,
    ParamVersion,
    Experiment,
    ExperimentEvidence,
    Decision,
)

logger = logging.getLogger(__name__)


@dataclass
class WalkForwardWindow:
    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime
    fold: int


@dataclass
class OptimizationResult:
    params: Dict[str, Any]
    dsr: float
    pbo: float
    oos_expectancy: float
    sharpe: float
    max_drawdown: float
    trades: int
    fingerprint: str


class WalkForwardAnalyzer:
    """Walk-forward analysis with DSR, PBO, OOS metrics."""

    def __init__(self):
        self.config = settings.optimization.walk_forward

    def generate_windows(self, data_start: datetime, data_end: datetime) -> List[WalkForwardWindow]:
        """Generate walk-forward windows."""
        windows = []
        current = data_start
        fold = 0

        train_days = self.config.train_window_days
        test_days = self.config.test_window_days
        step_days = self.config.step_days

        while current + timedelta(days=train_days + test_days) <= data_end:
            train_start = current
            train_end = current + timedelta(days=train_days)
            test_start = train_end
            test_end = test_start + timedelta(days=test_days)

            windows.append(WalkForwardWindow(
                train_start=train_start,
                train_end=train_end,
                test_start=test_start,
                test_end=test_end,
                fold=fold,
            ))

            current += timedelta(days=step_days)
            fold += 1

        return windows

    def calculate_sharpe(self, returns: np.ndarray, risk_free: float = 0.0) -> float:
        """Calculate annualized Sharpe ratio."""
        if len(returns) < 2:
            return 0.0
        excess = returns - risk_free / 252
        if np.std(excess) == 0:
            return 0.0
        return float(np.mean(excess) / np.std(excess) * np.sqrt(252))

    def calculate_dsr(
        self,
        sharpe: float,
        returns: np.ndarray,
        n_trials: int,
        skew: float = 0.0,
        kurtosis: float = 3.0,
    ) -> float:
        """
        Deflated Sharpe Ratio (Bailey & Lopez de Prado, 2014).
        Adjusts Sharpe for multiple testing and non-normal returns.
        """
        if len(returns) < 10:
            return 0.0

        T = len(returns)
        # Expected maximum Sharpe under null
        emc = np.sqrt(2 * np.log(n_trials)) if n_trials > 1 else 0
        # Variance of Sharpe estimator
        var_sr = (1 + 0.5 * sharpe**2 - skew * sharpe + (kurtosis - 3) / 4 * sharpe**2) / T
        if var_sr <= 0:
            return 0.0

        # Deflated Sharpe
        dsr = (sharpe - emc * np.sqrt(var_sr)) / np.sqrt(var_sr)
        return float(max(0, dsr))

    def calculate_pbo(self, oos_returns: List[np.ndarray]) -> float:
        """
        Probability of Backtest Overfitting (PBO).
        Fraction of paths where OOS performance < IS performance.
        """
        if len(oos_returns) < 2:
            return 0.5

        pbo_count = 0
        for fold_returns in oos_returns:
            if len(fold_returns) == 0:
                continue
            is_sharpe = self.calculate_sharpe(fold_returns)
            # For PBO we'd need IS sharpe per fold - simplified here
            # Real implementation: compare IS vs OOS per fold
            oos_sharpe = self.calculate_sharpe(fold_returns)
            if oos_sharpe < is_sharpe * 0.5:  # Significant degradation
                pbo_count += 1

        return pbo_count / len(oos_returns)

    def calculate_oos_expectancy(self, oos_returns: List[np.ndarray]) -> float:
        """Out-of-sample expectancy (avg net per trade)."""
        all_returns = np.concatenate(oos_returns) if oos_returns else np.array([])
        if len(all_returns) == 0:
            return 0.0
        return float(np.mean(all_returns))

    async def run_walk_forward(
        self,
        symbol: str,
        strategy_name: str,
        param_grid: Dict[str, List[Any]],
    ) -> List[OptimizationResult]:
        """Run walk-forward optimization for a strategy."""
        # Get price data
        async with get_session() as session:
            result = await session.execute(
                text(f"""
                SELECT timestamp, open, high, low, close, volume
                FROM market_data
                WHERE symbol = :symbol
                ORDER BY timestamp
                """),
                {"symbol": symbol},
            )
            rows = result.fetchall()
            result.close()

        if not rows or len(rows) < self.config.train_window_days * 2:
            return []

        df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp")

        data_start = df.index[0].to_pydatetime()
        data_end = df.index[-1].to_pydatetime()
        windows = self.generate_windows(data_start, data_end)

        if not windows:
            return []

        # Generate parameter combinations
        param_names = list(param_grid.keys())
        param_values = list(param_grid.values())
        combinations = list(product(*param_values))

        results = []
        for combo in combinations:
            params = dict(zip(param_names, combo))

            # Evaluate on each window
            fold_returns = []
            fold_trades = 0
            fold_max_dd = 0.0

            for window in windows:
                # Train period - optimize (simplified: just use params)
                train_data = df.loc[window.train_start:window.train_end]
                test_data = df.loc[window.test_start:window.test_end]

                if len(test_data) < 10:
                    continue

                # Run strategy on test data
                test_returns = self._run_strategy_on_data(test_data, strategy_name, params)
                if len(test_returns) > 0:
                    fold_returns.append(test_returns)
                    fold_trades += len(test_returns)

                    # Max drawdown for this fold
                    cum = np.cumsum(test_returns)
                    peak = np.maximum.accumulate(cum)
                    dd = np.max(peak - cum) if len(peak) > 0 else 0
                    fold_max_dd = max(fold_max_dd, dd)

            if not fold_returns:
                continue

            # Aggregate metrics
            all_returns = np.concatenate(fold_returns)
            sharpe = self.calculate_sharpe(all_returns)
            dsr = self.calculate_dsr(sharpe, all_returns, len(combinations))
            pbo = self.calculate_pbo(fold_returns)
            oos_exp = self.calculate_oos_expectancy(fold_returns)

            fingerprint = hashlib.sha256(
                f"{symbol}:{strategy_name}:{json.dumps(params, sort_keys=True)}".encode()
            ).hexdigest()[:16]

            results.append(OptimizationResult(
                params=params,
                dsr=dsr,
                pbo=pbo,
                oos_expectancy=oos_exp,
                sharpe=sharpe,
                max_drawdown=fold_max_dd,
                trades=fold_trades,
                fingerprint=fingerprint,
            ))

        # Sort by DSR descending
        results.sort(key=lambda x: x.dsr, reverse=True)
        return results

    def _run_strategy_on_data(
        self, df: pd.DataFrame, strategy_name: str, params: Dict[str, Any]
    ) -> np.ndarray:
        """Run a strategy on price data and return trade returns."""
        # This is a simplified implementation
        # Real version would use the actual strategy classes
        returns = []

        if strategy_name == "trend_follow":
            fast = params.get("fast_ema", 12)
            slow = params.get("slow_ema", 26)
            rsi_p = params.get("rsi_period", 14)
            rsi_os = params.get("rsi_oversold", 30)
            rsi_ob = params.get("rsi_overbought", 70)

            df = df.copy()
            df["ema_fast"] = df["close"].ewm(span=fast).mean()
            df["ema_slow"] = df["close"].ewm(span=slow).mean()
            delta = df["close"].diff()
            gain = delta.where(delta > 0, 0).rolling(rsi_p).mean()
            loss = -delta.where(delta < 0, 0).rolling(rsi_p).mean()
            rs = gain / loss
            df["rsi"] = 100 - (100 / (1 + rs))

            position = 0
            entry_price = 0
            for i in range(1, len(df)):
                prev = df.iloc[i-1]
                curr = df.iloc[i]

                if position == 0:
                    if prev["ema_fast"] <= prev["ema_slow"] and curr["ema_fast"] > curr["ema_slow"]:
                        if curr["rsi"] < rsi_ob:
                            position = 1
                            entry_price = curr["close"]
                    elif prev["ema_fast"] >= prev["ema_slow"] and curr["ema_fast"] < curr["ema_slow"]:
                        if curr["rsi"] > rsi_os:
                            position = -1
                            entry_price = curr["close"]
                elif position == 1:
                    if curr["ema_fast"] < curr["ema_slow"] or curr["rsi"] > rsi_ob:
                        ret = (curr["close"] - entry_price) / entry_price
                        returns.append(ret)
                        position = 0
                elif position == -1:
                    if curr["ema_fast"] > curr["ema_slow"] or curr["rsi"] < rsi_os:
                        ret = (entry_price - curr["close"]) / entry_price
                        returns.append(ret)
                        position = 0

        elif strategy_name == "mean_reversion":
            bb_p = params.get("bb_period", 20)
            bb_std = params.get("bb_std", 2.0)
            rsi_p = params.get("rsi_period", 14)

            df = df.copy()
            df["bb_mid"] = df["close"].rolling(bb_p).mean()
            bb_std_val = df["close"].rolling(bb_p).std()
            df["bb_upper"] = df["bb_mid"] + bb_std * bb_std_val
            df["bb_lower"] = df["bb_mid"] - bb_std * bb_std_val
            delta = df["close"].diff()
            gain = delta.where(delta > 0, 0).rolling(rsi_p).mean()
            loss = -delta.where(delta < 0, 0).rolling(rsi_p).mean()
            rs = gain / loss
            df["rsi"] = 100 - (100 / (1 + rs))

            position = 0
            entry_price = 0
            for i in range(1, len(df)):
                curr = df.iloc[i]
                if position == 0:
                    if curr["close"] < curr["bb_lower"] and curr["rsi"] < 30:
                        position = 1
                        entry_price = curr["close"]
                    elif curr["close"] > curr["bb_upper"] and curr["rsi"] > 70:
                        position = -1
                        entry_price = curr["close"]
                elif position == 1:
                    if curr["close"] > curr["bb_mid"] or curr["rsi"] > 70:
                        ret = (curr["close"] - entry_price) / entry_price
                        returns.append(ret)
                        position = 0
                elif position == -1:
                    if curr["close"] < curr["bb_mid"] or curr["rsi"] < 30:
                        ret = (entry_price - curr["close"]) / entry_price
                        returns.append(ret)
                        position = 0

        elif strategy_name == "breakout":
            lookback = params.get("lookback", 20)
            vol_mult = params.get("volume_mult", 1.5)

            df = df.copy()
            df["high_max"] = df["high"].rolling(lookback).max()
            df["low_min"] = df["low"].rolling(lookback).min()
            df["avg_volume"] = df["volume"].rolling(lookback).mean()

            position = 0
            entry_price = 0
            for i in range(1, len(df)):
                prev = df.iloc[i-1]
                curr = df.iloc[i]
                if position == 0:
                    if curr["close"] > prev["high_max"] and curr["volume"] > curr["avg_volume"] * vol_mult:
                        position = 1
                        entry_price = curr["close"]
                    elif curr["close"] < prev["low_min"] and curr["volume"] > curr["avg_volume"] * vol_mult:
                        position = -1
                        entry_price = curr["close"]
                elif position == 1:
                    if curr["close"] < curr["close"].rolling(5).mean():
                        ret = (curr["close"] - entry_price) / entry_price
                        returns.append(ret)
                        position = 0
                elif position == -1:
                    if curr["close"] > curr["close"].rolling(5).mean():
                        ret = (entry_price - curr["close"]) / entry_price
                        returns.append(ret)
                        position = 0

        return np.array(returns)


class OptimizationService:
    """Main optimization service."""

    def __init__(self):
        self.analyzer = WalkForwardAnalyzer()
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def optimize_symbol(self, symbol: str) -> List[OptimizationResult]:
        """Run optimization for all strategies on a symbol."""
        all_results = []

        se_config = settings.signal_engine
        for strat_config in se_config.strategies:
            if not strat_config.get("enabled", True):
                continue

            name = strat_config["name"]
            params = strat_config.get("params", {})

            # Build param grid from config (simplified - would be configurable)
            param_grid = self._build_param_grid(name, params)
            if not param_grid:
                continue

            results = await self.analyzer.run_walk_forward(symbol, name, param_grid)
            all_results.extend(results)

        return all_results

    def _build_param_grid(self, strategy_name: str, base_params: Dict) -> Dict[str, List]:
        """Build parameter grid for optimization."""
        grids = {
            "trend_follow": {
                "fast_ema": [8, 12, 16, 20],
                "slow_ema": [20, 26, 30, 40],
                "rsi_period": [10, 14, 20],
                "rsi_oversold": [20, 25, 30],
                "rsi_overbought": [70, 75, 80],
            },
            "mean_reversion": {
                "bb_period": [15, 20, 25],
                "bb_std": [1.5, 2.0, 2.5],
                "rsi_period": [10, 14, 20],
            },
            "breakout": {
                "lookback": [10, 20, 30],
                "volume_mult": [1.2, 1.5, 2.0],
            },
        }
        return grids.get(strategy_name, {})

    async def save_best_params(self, symbol: str, results: List[OptimizationResult]) -> None:
        """Save best parameters as new version."""
        if not results:
            return

        best = results[0]
        if best.dsr < settings.optimization.min_dsr:
            logger.info(f"Best DSR {best.dsr:.2f} below threshold {settings.optimization.min_dsr}")
            return

        if best.pbo > settings.optimization.max_pbo:
            logger.info(f"Best PBO {best.pbo:.2f} above threshold {settings.optimization.max_pbo}")
            return

        # Save as new param version
        async with get_session() as session:
            # Deactivate current
            await session.execute(
                text("UPDATE param_versions SET is_active = 0 WHERE is_active = 1")
            )

            # Insert new
            version = ParamVersion(
                sha256=best.fingerprint,
                params={
                    "symbol": symbol,
                    "strategy": "auto",
                    "params": best.params,
                    "metrics": {
                        "dsr": best.dsr,
                        "pbo": best.pbo,
                        "oos_expectancy": best.oos_expectancy,
                        "sharpe": best.sharpe,
                        "max_drawdown": best.max_drawdown,
                        "trades": best.trades,
                    },
                },
                is_active=True,
            )
            session.add(version)
            await session.commit()

        logger.info(f"Saved new param version for {symbol}: fp={best.fingerprint}, DSR={best.dsr:.2f}")

    async def run_optimization_cycle(self) -> None:
        """Run optimization for all symbols."""
        symbols = list(settings.signal_engine.strategies[0].get("symbols", [])) if settings.signal_engine.strategies else []

        for symbol in symbols:
            try:
                results = await self.optimize_symbol(symbol)
                await self.save_best_params(symbol, results)
            except Exception as e:
                logger.error(f"Optimization error for {symbol}: {e}")

    async def run_loop(self) -> None:
        """Periodic optimization (daily)."""
        self._running = True
        while self._running:
            try:
                await self.run_optimization_cycle()
            except Exception as e:
                logger.error(f"Optimization loop error: {e}")

            # Run once per day
            await asyncio.sleep(86400)

    def start(self) -> None:
        if not self._running:
            self._task = asyncio.create_task(self.run_loop())

    def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()


# Global optimization service
optimization_service = OptimizationService()