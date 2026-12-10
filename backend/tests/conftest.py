# HSC Borsa Analiz - Pytest Fixtures
import pytest
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

from app.core.config import Settings
from app.core.database import init_db, close_db, get_session
from app.core.security import encryption_service, api_key_manager, rate_limiter, audit_logger
from app.core.compliance import compliance_manager, financial_compliance


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Note: Database initialization is skipped for unit tests to avoid I/O errors
# Use @pytest.mark.integration for tests that need database


@pytest.fixture
async def db_session():
    """Provide database session for tests (mock for unit tests)"""
    # For unit tests, we don't need a real database
    # Integration tests should override this fixture
    yield MagicMock()


@pytest.fixture
def mock_ws_client():
    """Mock WebSocket client"""
    client = AsyncMock()
    client.messages = AsyncMock()
    client.messages.stream = asyncio.Queue()
    client.connected = True
    client.device = "test"
    return client


@pytest.fixture
def sample_chart_points():
    """Sample chart data for testing"""
    from app.core.chart_service import ChartPoint
    base_time = datetime.utcnow()
    points = []
    for i in range(100):
        points.append(ChartPoint(
            time=base_time + timedelta(minutes=i),
            open=100 + i * 0.1,
            high=101 + i * 0.1,
            low=99 + i * 0.1,
            close=100.5 + i * 0.1,
            volume=1000 + i * 10,
        ))
    return points


@pytest.fixture
def sample_alarms():
    """Sample alarms for testing"""
    from app.core.alarm_service import PriceAlarm, AlarmType, AlarmCondition, AlarmSeverity
    return [
        PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.price_above,
            condition=AlarmCondition.greater_than,
            target_value=50000,
            severity=AlarmSeverity.warning,
        ),
        PriceAlarm(
            id="alarm_2",
            symbol="ETHUSDT",
            type=AlarmType.price_below,
            condition=AlarmCondition.less_than,
            target_value=3000,
            severity=AlarmSeverity.critical,
        ),
    ]


@pytest.fixture
def sample_strategy():
    """Sample visual strategy for testing"""
    from app.core.strategy_builder import VisualStrategy, StrategyBlock, StrategyBlockType
    strategy = VisualStrategy(
        id="test_strat",
        name="Test Strategy",
        symbol="BTCUSDT",
    )
    strategy.blocks.append(StrategyBlock(
        id="block_1",
        type=StrategyBlockType.ema_crossover,
        parameters={"fast": 12, "slow": 26},
    ))
    strategy.blocks.append(StrategyBlock(
        id="block_2",
        type=StrategyBlockType.take_profit,
        parameters={"percent": 2},
    ))
    return strategy


@pytest.fixture(autouse=True)
def reset_singletons():
    """Reset singleton state between tests"""
    # Reset audit logger
    audit_logger._events.clear()

    # Reset API key manager
    api_key_manager._keys.clear()
    api_key_manager._prefix_index.clear()

    # Reset rate limiter
    rate_limiter._buckets.clear()

    # Reset compliance manager
    compliance_manager.subject_requests.clear()
    compliance_manager.consent_records.clear()
    compliance_manager.data_breach_log.clear()

    yield

    # Cleanup after test
    audit_logger._events.clear()
    api_key_manager._keys.clear()
    api_key_manager._prefix_index.clear()
    rate_limiter._buckets.clear()


@pytest.fixture
def test_settings():
    """Test configuration settings"""
    return Settings(
        TWELVE_DATA_API_KEY="test_key",
        ALPHAVANTAGE_API_KEY="test_key",
        MOBILE_AUTH_USERNAME="test",
        MOBILE_AUTH_PASSWORD="test",
    )