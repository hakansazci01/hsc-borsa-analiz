# HSC Borsa Analiz - Chart Service (Backend)
# Minimal chart service for backend endpoints
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any
from enum import Enum
from dataclasses import dataclass

class ChartTimeframe(str, Enum):
    m1 = "1m"
    m5 = "5m"
    m15 = "15m"
    m30 = "30m"
    h1 = "1h"
    h4 = "4h"
    d1 = "1d"
    w1 = "1w"


@dataclass
class ChartPoint:
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    @classmethod
    def from_market_data(cls, data: Dict[str, Any]) -> "ChartPoint":
        timestamp = data.get("timestamp")
        if isinstance(timestamp, (int, float)):
            if timestamp > 1e12:  # milliseconds
                time = datetime.fromtimestamp(timestamp / 1000)
            else:  # seconds
                time = datetime.fromtimestamp(timestamp)
        else:
            time = datetime.now(timezone.utc)
        return cls(
            time=time,
            open=float(data.get("open", 0)),
            high=float(data.get("high", 0)),
            low=float(data.get("low", 0)),
            close=float(data.get("close", 0)),
            volume=float(data.get("volume", 0)),
        )


class ChartService:
    """Minimal chart service for backend."""

    def __init__(self):
        self._cached_data: Dict[str, List[ChartPoint]] = {}
        self._indicators: Dict[str, Dict[str, Any]] = {}
        self._current_symbol = "BTCUSDT"
        self._current_timeframe = ChartTimeframe.m15

    @property
    def current_symbol(self) -> str:
        return self._current_symbol

    @property
    def current_timeframe(self) -> ChartTimeframe:
        return self._current_timeframe

    def set_symbol(self, symbol: str) -> None:
        self._current_symbol = symbol

    def set_timeframe(self, timeframe: ChartTimeframe) -> None:
        self._current_timeframe = timeframe

    def get_data(self, symbol: str, limit: int = 500) -> List[ChartPoint]:
        """Get chart data for symbol."""
        data = self._cached_data.get(symbol, [])
        return data[-limit:] if data else []

    def get_indicators(self, symbol: str) -> Dict[str, Any]:
        """Get indicators for symbol."""
        return self._indicators.get(symbol, {})

    def add_data_point(self, symbol: str, point: ChartPoint) -> None:
        """Add a new data point."""
        if symbol not in self._cached_data:
            self._cached_data[symbol] = []
        self._cached_data[symbol].append(point)
        # Keep only last 5000 points
        if len(self._cached_data[symbol]) > 5000:
            self._cached_data[symbol] = self._cached_data[symbol][-5000:]


# Global instance
chart_service = ChartService()