# HSC Borsa Analiz - Chart Service Tests (Backend Minimal Implementation)
# Note: Full chart service with indicators is implemented in Flutter app (Dart)
# This tests the backend minimal chart service for data serving
import pytest
from datetime import datetime, timedelta

from app.core.chart_service import (
    ChartService,
    ChartTimeframe,
    ChartPoint,
)


class TestChartService:
    def setup_method(self):
        self.service = ChartService()

    def test_initialization(self):
        assert self.service.current_symbol == "BTCUSDT"
        assert self.service.current_timeframe == ChartTimeframe.m15

    def test_set_symbol(self):
        self.service.set_symbol("ETHUSDT")
        assert self.service.current_symbol == "ETHUSDT"

    def test_set_timeframe(self):
        self.service.set_timeframe(ChartTimeframe.h1)
        assert self.service.current_timeframe == ChartTimeframe.h1

    def test_get_data_empty(self):
        """Test getting data for symbol with no cached data."""
        data = self.service.get_data("UNKNOWN")
        assert data == []

    def test_add_and_get_data(self):
        point = ChartPoint(
            time=datetime.utcnow(),
            open=100.0,
            high=105.0,
            low=99.0,
            close=103.0,
            volume=1000.0,
        )
        self.service.add_data_point("TEST", point)
        data = self.service.get_data("TEST", limit=10)
        assert len(data) == 1
        assert data[0].close == 103.0


class TestChartPoint:
    def test_from_market_data(self):
        data = {
            'timestamp': 1700000000000,
            'open': 100.0,
            'high': 105.0,
            'low': 99.0,
            'close': 103.0,
            'volume': 1000.0,
        }
        point = ChartPoint.from_market_data(data)
        assert point.open == 100.0
        assert point.high == 105.0
        assert point.low == 99.0
        assert point.close == 103.0
        assert point.volume == 1000.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])