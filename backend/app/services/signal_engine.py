# HSC Borsa Analiz - Signal Engine
# Strategy evaluation, signal generation, decision making
import asyncio
import hashlib
import json
import logging
import numpy as np
import pandas as pd
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from sqlalchemy import text

# Optional TA-Lib with fallback implementations
try:
    import ta
    from ta.trend import EMAIndicator, SMAIndicator, MACD, ADXIndicator, IchimokuIndicator
    from ta.momentum import RSIIndicator, StochasticOscillator, WilliamsRIndicator
    from ta.volatility import BollingerBands, AverageTrueRange, KeltnerChannel
    from ta.volume import VolumeWeightedAveragePrice, OnBalanceVolumeIndicator
    TA_AVAILABLE = True
except ImportError:
    TA_AVAILABLE = False
    logging.warning("TA-Lib not available, using fallback implementations")

# Fallback indicator implementations
def ema_indicator(series: pd.Series, window: int) -> pd.Series:
    """Exponential Moving Average fallback."""
    return series.ewm(span=window, adjust=False).mean()

def sma_indicator(series: pd.Series, window: int) -> pd.Series:
    """Simple Moving Average fallback."""
    return series.rolling(window=window).mean()

def rsi_indicator(series: pd.Series, window: int) -> pd.Series:
    """RSI fallback."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(window=window).mean()
    loss = -delta.where(delta < 0, 0).rolling(window=window).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def bollinger_bands(series: pd.Series, window: int, window_dev: float) -> tuple:
    """Bollinger Bands fallback."""
    mid = series.rolling(window=window).mean()
    std = series.rolling(window=window).std()
    upper = mid + window_dev * std
    lower = mid - window_dev * std
    return upper, mid, lower

def macd_indicator(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
    """MACD fallback."""
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

def stochastic_indicator(series: pd.Series, window: int = 14, smooth_window: int = 3) -> tuple:
    """Stochastic Oscillator fallback."""
    low_min = series.rolling(window=window).min()
    high_max = series.rolling(window=window).max()
    k = 100 * (series - low_min) / (high_max - low_min)
    d = k.rolling(window=smooth_window).mean()
    return k, d

def atr_indicator(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """Average True Range fallback."""
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=window).mean()

def adx_indicator(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """Average Directional Index fallback."""
    # Simplified ADX implementation
    return pd.Series(index=close.index, data=25.0)  # Placeholder

def williams_r(series: pd.Series, window: int = 14) -> pd.Series:
    """Williams %R fallback."""
    high_max = series.rolling(window=window).max()
    low_min = series.rolling(window=window).min()
    return -100 * (high_max - series) / (high_max - low_min)

def cci_indicator(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20) -> pd.Series:
    """Commodity Channel Index fallback."""
    typical_price = (high + low + close) / 3
    sma = typical_price.rolling(window=window).mean()
    mad = typical_price.rolling(window=window).apply(lambda x: np.mean(np.abs(x - x.mean())))
    return (typical_price - sma) / (0.015 * mad)

def obv_indicator(close: pd.Series, volume: pd.Series) -> pd.Series:
    """On Balance Volume fallback."""
    obv = (np.sign(close.diff()) * volume).fillna(0).cumsum()
    return obv

def vwap_indicator(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, window: int = 20) -> pd.Series:
    """VWAP fallback."""
    typical_price = (high + low + close) / 3
    vwap = (typical_price * volume).rolling(window=window).sum() / volume.rolling(window=window).sum()
    return vwap

def keltner_channel(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20, mult: float = 2.0) -> tuple:
    """Keltner Channel fallback."""
    ema = close.ewm(span=window, adjust=False).mean()
    atr = atr_indicator(high, low, close, window)
    upper = ema + mult * atr
    lower = ema - mult * atr
    return upper, ema, lower

def ichimoku(high: pd.Series, low: pd.Series, close: pd.Series) -> tuple:
    """Ichimoku Cloud fallback (simplified)."""
    tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2
    kijun = (high.rolling(26).max() + low.rolling(26).min()) / 2
    senkou_a = (tenkan + kijun) / 2
    senkou_b = (high.rolling(52).max() + low.rolling(52).min()) / 2
    chikou = close.shift(-26)
    return tenkan, kijun, senkou_a, senkou_b, chikou


# Fallback indicator implementations
def ema_indicator(series: pd.Series, window: int) -> pd.Series:
    """Exponential Moving Average fallback."""
    return series.ewm(span=window, adjust=False).mean()

def sma_indicator(series: pd.Series, window: int) -> pd.Series:
    """Simple Moving Average fallback."""
    return series.rolling(window=window).mean()

def rsi_indicator(series: pd.Series, window: int) -> pd.Series:
    """RSI fallback."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(window=window).mean()
    loss = -delta.where(delta < 0, 0).rolling(window=window).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def bollinger_bands(series: pd.Series, window: int, window_dev: float) -> tuple:
    """Bollinger Bands fallback."""
    mid = series.rolling(window=window).mean()
    std = series.rolling(window=window).std()
    upper = mid + window_dev * std
    lower = mid - window_dev * std
    return upper, mid, lower

def macd_indicator(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
    """MACD fallback."""
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

from app.core.config import settings
from app.core.database import (
    get_session,
    Decision,
    HistoryPoint,
    Signal,
    PortfolioPosition,
    MarketData,
    ParamVersion,
)
from app.ws.manager import manager
# Import shared DB write lock to prevent concurrent session conflicts
from app.services.data_feeds import _db_write_lock

logger = logging.getLogger(__name__)


class SignalType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class DecisionStatus(str, Enum):
    GO = "GO"
    NO_GO = "NO-GO"
    PENDING = "PENDING"


@dataclass
class StrategyParams:
    """Base strategy parameters."""
    name: str
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StrategySignal:
    symbol: str
    strategy: str
    signal: SignalType
    strength: float  # 0.0 - 1.0
    price: float
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseStrategy(ABC):
    """Abstract base class for trading strategies."""

    def __init__(self, params: StrategyParams):
        self.params = params
        self.name = params.name

    @abstractmethod
    def evaluate(self, df: pd.DataFrame) -> SignalType:
        """Evaluate strategy on price data."""
        pass

    def calculate_strength(self, df: pd.DataFrame, signal: SignalType) -> float:
        """Calculate signal strength (0-1)."""
        return 1.0


class TrendFollowStrategy(BaseStrategy):
    """Trend following with EMA crossover + RSI filter."""

    def _enrich(self, df: pd.DataFrame) -> pd.DataFrame:
        """Gösterge sütunlarını aynı df üzerine ekler; evaluate ve
        calculate_strength aynı gösterge-enjekte çerçeveyi kullanır."""
        fast_ema = self.params.params.get("fast_ema", 12)
        slow_ema = self.params.params.get("slow_ema", 26)
        rsi_period = self.params.params.get("rsi_period", 14)
        if TA_AVAILABLE:
            df["ema_fast"] = EMAIndicator(df["close"], window=fast_ema).ema_indicator()
            df["ema_slow"] = EMAIndicator(df["close"], window=slow_ema).ema_indicator()
            df["rsi"] = RSIIndicator(df["close"], window=rsi_period).rsi()
        else:
            df["ema_fast"] = ema_indicator(df["close"], fast_ema)
            df["ema_slow"] = ema_indicator(df["close"], slow_ema)
            df["rsi"] = rsi_indicator(df["close"], rsi_period)
        return df

    def evaluate(self, df: pd.DataFrame) -> SignalType:
        if len(df) < max(self.params.params.get("slow_ema", 26), self.params.params.get("rsi_period", 14)) + 10:
            return SignalType.HOLD

        rsi_oversold = self.params.params.get("rsi_oversold", 30)
        rsi_overbought = self.params.params.get("rsi_overbought", 70)
        df = self._enrich(df)
        current = df.iloc[-1]
        prev = df.iloc[-2]

        # Golden cross + RSI not overbought
        if prev["ema_fast"] <= prev["ema_slow"] and current["ema_fast"] > current["ema_slow"]:
            if current["rsi"] < rsi_overbought:
                return SignalType.BUY

        # Death cross + RSI not oversold
        if prev["ema_fast"] >= prev["ema_slow"] and current["ema_fast"] < current["ema_slow"]:
            if current["rsi"] > rsi_oversold:
                return SignalType.SELL

        return SignalType.HOLD

    def calculate_strength(self, df: pd.DataFrame, signal: SignalType) -> float:
        if signal == SignalType.HOLD:
            return 0.0
        df = self._enrich(df)
        current = df.iloc[-1]
        rsi = current.get("rsi", 50)
        ema_diff = abs(current.get("ema_fast", 0) - current.get("ema_slow", 0))
        ema_avg = (current.get("ema_fast", 0) + current.get("ema_slow", 0)) / 2
        ema_strength = min(ema_diff / ema_avg * 100, 1.0) if ema_avg > 0 else 0
        rsi_strength = (70 - rsi) / 40 if signal == SignalType.BUY else (rsi - 30) / 40
        rsi_strength = max(0, min(1, rsi_strength))
        return (ema_strength + rsi_strength) / 2


class MeanReversionStrategy(BaseStrategy):
    """Mean reversion with Bollinger Bands."""

    def _enrich(self, df: pd.DataFrame) -> pd.DataFrame:
        bb_period = self.params.params.get("bb_period", 20)
        bb_std = self.params.params.get("bb_std", 2.0)
        rsi_period = self.params.params.get("rsi_period", 14)
        if TA_AVAILABLE:
            bb = BollingerBands(df["close"], window=bb_period, window_dev=bb_std)
            df["bb_upper"] = bb.bollinger_hband()
            df["bb_lower"] = bb.bollinger_lband()
            df["bb_mid"] = bb.bollinger_mavg()
            df["rsi"] = RSIIndicator(df["close"], window=rsi_period).rsi()
        else:
            upper, mid, lower = bollinger_bands(df["close"], bb_period, bb_std)
            df["bb_upper"] = upper
            df["bb_lower"] = lower
            df["bb_mid"] = mid
            df["rsi"] = rsi_indicator(df["close"], rsi_period)
        return df

    def evaluate(self, df: pd.DataFrame) -> SignalType:
        if len(df) < self.params.params.get("bb_period", 20) + 10:
            return SignalType.HOLD
        df = self._enrich(df)
        current = df.iloc[-1]

        # Price below lower band + RSI oversold -> BUY
        if current["close"] < current["bb_lower"] and current["rsi"] < 30:
            return SignalType.BUY

        # Price above upper band + RSI overbought -> SELL
        if current["close"] > current["bb_upper"] and current["rsi"] > 70:
            return SignalType.SELL

        return SignalType.HOLD

    def calculate_strength(self, df: pd.DataFrame, signal: SignalType) -> float:
        if signal == SignalType.HOLD:
            return 0.0
        df = self._enrich(df)
        current = df.iloc[-1]
        bb_width = current.get("bb_upper", 0) - current.get("bb_lower", 0)
        if bb_width == 0:
            return 0.5
        if signal == SignalType.BUY:
            distance = (current["bb_lower"] - current["close"]) / bb_width
        else:
            distance = (current["close"] - current["bb_upper"]) / bb_width
        rsi = current.get("rsi", 50)
        rsi_strength = (30 - rsi) / 30 if signal == SignalType.BUY else (rsi - 70) / 30
        rsi_strength = max(0, min(1, rsi_strength))
        distance_strength = min(abs(distance) * 2, 1.0)
        return (distance_strength + rsi_strength) / 2


class BreakoutStrategy(BaseStrategy):
    """Breakout with volume confirmation."""

    def _enrich(self, df: pd.DataFrame) -> pd.DataFrame:
        lookback = self.params.params.get("lookback", 20)
        df["high_max"] = df["high"].rolling(lookback).max()
        df["low_min"] = df["low"].rolling(lookback).min()
        df["avg_volume"] = df["volume"].rolling(lookback).mean()
        return df

    def evaluate(self, df: pd.DataFrame) -> SignalType:
        if len(df) < self.params.params.get("lookback", 20) + 5:
            return SignalType.HOLD

        volume_mult = self.params.params.get("volume_mult", 1.5)
        df = self._enrich(df)
        current = df.iloc[-1]
        prev = df.iloc[-2]

        # Upward breakout: current close > previous candle's rolling high_max
        if current["close"] > prev["high_max"] and current["volume"] > current["avg_volume"] * volume_mult:
            return SignalType.BUY

        # Downward breakout: current close < previous candle's rolling low_min
        if current["close"] < prev["low_min"] and current["volume"] > current["avg_volume"] * volume_mult:
            return SignalType.SELL

        return SignalType.HOLD

    def calculate_strength(self, df: pd.DataFrame, signal: SignalType) -> float:
        if signal == SignalType.HOLD:
            return 0.0
        df = self._enrich(df)
        current = df.iloc[-1]
        prev = df.iloc[-2]
        volume_ratio = current["volume"] / current["avg_volume"] if current["avg_volume"] > 0 else 1
        volume_strength = min(volume_ratio / 3, 1.0)
        price_strength = 0.5
        if signal == SignalType.BUY:
            # evaluate() ile aynı referans: önceki mumun rolling high_max'i
            high_max = prev["high_max"]
            price_strength = min((current["close"] - high_max) / high_max * 100, 1.0) if high_max > 0 else 0.5
        else:
            # evaluate() ile aynı referans: önceki mumun rolling low_min'i
            low_min = prev["low_min"]
            price_strength = min((low_min - current["close"]) / low_min * 100, 1.0) if low_min > 0 else 0.5
        return (volume_strength + price_strength) / 2


STRATEGY_CLASSES = {
    "trend_follow": TrendFollowStrategy,
    "mean_reversion": MeanReversionStrategy,
    "breakout": BreakoutStrategy,
}


class SignalEngine:
    """Main signal engine coordinating all strategies."""

    def __init__(self):
        self.strategies: Dict[str, BaseStrategy] = {}
        self.symbol_strategies: Dict[str, List[str]] = defaultdict(list)
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._last_signals: Dict[str, StrategySignal] = {}
        self._decision_seq = 0

    def initialize(self) -> None:
        """Initialize strategies from config."""
        se_config = settings.signal_engine
        for strat_config in se_config.strategies:
            if not strat_config.get("enabled", True):
                continue
            name = strat_config["name"]
            params = StrategyParams(name=name, params=strat_config.get("params", {}))
            symbols = strat_config.get("symbols", [])

            strategy_class = STRATEGY_CLASSES.get(name)
            if not strategy_class:
                logger.warning(f"Unknown strategy: {name}")
                continue

            strategy = strategy_class(params)
            self.strategies[name] = strategy

            for symbol in symbols:
                self.symbol_strategies[symbol].append(name)

        logger.info(f"Initialized {len(self.strategies)} strategies for {len(self.symbol_strategies)} symbols")

    async def _get_price_data(self, symbol: str, limit: int = 200) -> Optional[pd.DataFrame]:
        """Get price data from database."""
        async with get_session() as session:
            result = await session.execute(
                text(f"""
                SELECT timestamp, open, high, low, close, volume
                FROM market_data
                WHERE symbol = :symbol
                ORDER BY timestamp DESC
                LIMIT :limit
                """),
                {"symbol": symbol, "limit": limit},
            )
            rows = result.fetchall()
            result.close()  # poller oturumu: açık imleç havuzu kirletmesin

        if not rows:
            return None

        df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    async def evaluate_symbol(self, symbol: str) -> List[StrategySignal]:
        """Evaluate all strategies for a symbol."""
        df = await self._get_price_data(symbol)
        if df is None or len(df) < 30:
            return []

        signals = []
        for strat_name in self.symbol_strategies.get(symbol, []):
            strategy = self.strategies.get(strat_name)
            if not strategy:
                continue

            try:
                signal_type = strategy.evaluate(df)
                strength = strategy.calculate_strength(df, signal_type)
                current_price = df.iloc[-1]["close"]

                signal = StrategySignal(
                    symbol=symbol,
                    strategy=strat_name,
                    signal=signal_type,
                    strength=strength,
                    price=current_price,
                    timestamp=datetime.now(timezone.utc),
                    metadata={"df_len": len(df)},
                )
                signals.append(signal)

                # Store in DB (with DB write lock to prevent concurrent session conflicts)
                async with _db_write_lock:
                    async with get_session() as session:
                        db_signal = Signal(
                            symbol=symbol,
                            strategy=strat_name,
                            signal_type=signal_type.value,
                            strength=strength,
                            price=current_price,
                            metadata=signal.metadata,
                        )
                        session.add(db_signal)
                        await session.commit()

            except Exception as e:
                logger.error(f"Strategy {strat_name} error for {symbol}: {e}")

        return signals

    async def make_decision(self, symbol: str, signals: List[StrategySignal]) -> Optional[Decision]:
        """Combine signals into a decision (GO/NO-GO)."""
        if not signals:
            return None

        # Aggregate signals
        buy_strength = sum(s.strength for s in signals if s.signal == SignalType.BUY)
        sell_strength = sum(s.strength for s in signals if s.signal == SignalType.SELL)
        hold_count = sum(1 for s in signals if s.signal == SignalType.HOLD)

        # Determine action
        if buy_strength > sell_strength and buy_strength > 0.5:
            action = SignalType.BUY
            net_strength = buy_strength - sell_strength
        elif sell_strength > buy_strength and sell_strength > 0.5:
            action = SignalType.SELL
            net_strength = sell_strength - buy_strength
        else:
            action = SignalType.HOLD
            net_strength = 0.0

        # Check GO/NO-GO criteria
        go_no_go = await self._check_go_no_go(symbol, signals, action, net_strength)

        # Calculate estimated net (simplified)
        portfolio_config = settings.portfolio
        position_size = portfolio_config.initial_capital_try * portfolio_config.risk_per_trade_pct
        estimated_net = net_strength * position_size * 0.01  # rough estimate

        # Create decision (seq'yi VERITABANI atar: kalici DB'de eski kayitlarla
        # cakismasin; onceki bellek-içi sayaç her açılışta sıfırdan başlıyordu).
        fingerprint = self._generate_fingerprint(symbol, signals)

        decision = Decision(
            reason_code=self._get_reason_code(signals, action),
            fingerprint=fingerprint,
            device="server",
            status=DecisionStatus.GO.value if go_no_go else DecisionStatus.NO_GO.value,
            net=estimated_net,
            at=datetime.now(timezone.utc),
        )

        # Store decision (with DB write lock to prevent concurrent session conflicts)
        async with _db_write_lock:
            async with get_session() as session:
                session.add(decision)
                await session.commit()
        self._decision_seq = int(decision.seq or self._decision_seq)

        # Store history point
        history = HistoryPoint(
            at=decision.at,
            reason=decision.reason_code,
            net=decision.net,
        )
        async with _db_write_lock:
            async with get_session() as session:
                session.add(history)
                await session.commit()

        # Broadcast to mobile devices
        await manager.broadcast(
            action="focus_page",
            target="decisions" if go_no_go else "health",
            payload={"symbol": symbol, "decision_seq": self._decision_seq},
        )

        logger.info(f"Decision for {symbol}: {action.value} | {decision.status} | NET: {decision.net:.2f} | fp: {fingerprint[:8]}")
        return decision

    def _generate_fingerprint(self, symbol: str, signals: List[StrategySignal]) -> str:
        """Generate deterministic fingerprint for decision."""
        data = f"{symbol}:{sorted([f'{s.strategy}:{s.signal.value}:{s.strength:.3f}' for s in signals])}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def _get_reason_code(self, signals: List[StrategySignal], action: SignalType) -> str:
        """Generate reason code from signals."""
        active = [s.strategy for s in signals if s.signal == action]
        return f"{action.value}_{'+'.join(active)}" if active else f"{action.value}_none"

    async def _check_go_no_go(
        self, symbol: str, signals: List[StrategySignal], action: SignalType, net_strength: float
    ) -> bool:
        """Check GO/NO-GO criteria."""
        gng_config = settings.go_no_go
        if not gng_config.enabled:
            return True  # Default to GO if not configured

        # Simplified checks - real implementation would use optimization results
        # For now, require at least 2 agreeing strategies with decent strength
        agreeing = [s for s in signals if s.signal == action and s.strength > 0.6]
        if len(agreeing) < 2:
            return False

        # Check risk limits
        risk_config = settings.risk
        # Would check portfolio drawdown, volatility, concentration here

        return True

    async def run_cycle(self) -> None:
        """Run one evaluation cycle for all symbols."""
        symbols = list(self.symbol_strategies.keys())
        for symbol in symbols:
            try:
                signals = await self.evaluate_symbol(symbol)
                if signals:
                    await self.make_decision(symbol, signals)
            except Exception as e:
                logger.error(f"Signal engine error for {symbol}: {e}")

    async def run_loop(self) -> None:
        """Main signal engine loop."""
        self._running = True
        self.initialize()
        logger.info("Signal engine started")

        while self._running:
            start = datetime.now(timezone.utc)
            try:
                await self.run_cycle()
            except Exception as e:
                logger.error(f"Signal engine cycle error: {e}")

            elapsed = (datetime.now(timezone.utc) - start).total_seconds()
            interval = settings.signal_engine.evaluation_interval_sec
            sleep_time = max(0, interval - elapsed)
            await asyncio.sleep(sleep_time)

    def start(self) -> None:
        if not self._running:
            self._task = asyncio.create_task(self.run_loop())

    def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()


# Global signal engine
signal_engine = SignalEngine()
