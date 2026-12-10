# HSC Borsa Analiz - Alarm Service Tests
import pytest
import time
from datetime import datetime, timedelta

from app.services.alarm_service import (
    AlarmService,
    PriceAlarm,
    AlarmType,
    AlarmCondition,
    AlarmSeverity,
    AlarmEventType,
)


class TestPriceAlarm:
    def test_create_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
            severity=AlarmSeverity.warning,
        )
        assert alarm.symbol == "BTCUSDT"
        assert alarm.type == AlarmType.priceAbove
        assert alarm.target_value == 50000

    def test_alarm_copy(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceBelow,
            condition=AlarmCondition.lessThan,
            target_value=40000,
        )
        copied = alarm.copy_with(triggered=True, triggered_at=datetime.utcnow())
        assert copied.triggered
        assert copied.triggered_at is not None
        assert copied.id == "alarm_1"

    def test_alarm_json(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="ETHUSDT",
            type=AlarmType.rsiOversold,
            condition=AlarmCondition.lessThan,
            target_value=30,
            metadata={"period": 14},
        )
        json_data = alarm.to_json()
        assert json_data["symbol"] == "ETHUSDT"
        assert json_data["type"] == "rsi_oversold"
        assert json_data["metadata"]["period"] == 14

        restored = PriceAlarm.from_json(json_data)
        assert restored.symbol == alarm.symbol
        assert restored.metadata["period"] == 14


class TestAlarmService:
    def setup_method(self):
        self.service = AlarmService()

    async def test_add_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
        )
        await self.service.add_alarm(alarm)
        alarms = self.service.get_alarms_for_symbol("BTCUSDT")
        assert len(alarms) == 1

    async def test_remove_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
        )
        self.service._alarms.append(alarm)
        await self.service.remove_alarm("alarm_1")
        alarms = self.service.get_alarms_for_symbol("BTCUSDT")
        assert len(alarms) == 0

    async def test_toggle_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
            enabled=True,
        )
        self.service._alarms.append(alarm)
        await self.service.toggle_alarm("alarm_1", False)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert not alarm.enabled

    async def test_reset_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
            triggered=True,
            triggered_at=datetime.utcnow(),
        )
        self.service._alarms.append(alarm)
        await self.service.reset_alarm("alarm_1")
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert not alarm.triggered
        assert alarm.triggered_at is None

    async def test_price_above_alarm(self):
        await self.service.initialize()
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
        )
        self.service._alarms.append(alarm)

        # Price below threshold - should not trigger
        await self.service.check_alarms("BTCUSDT", 49000, 48000, 49500, 48500, 1000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert not alarm.triggered

        # Price above threshold - should trigger
        await self.service.check_alarms("BTCUSDT", 51000, 50000, 51500, 50500, 1000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert alarm.triggered
        assert alarm.triggered_at is not None

    async def test_price_below_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceBelow,
            condition=AlarmCondition.lessThan,
            target_value=40000,
        )
        self.service._alarms.append(alarm)
        await self.service.initialize()

        # Price above threshold - should not trigger
        await self.service.check_alarms("BTCUSDT", 41000, 40000, 41500, 40500, 1000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert not alarm.triggered

        # Price below threshold - should trigger
        await self.service.check_alarms("BTCUSDT", 39000, 39500, 40000, 38500, 1000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert alarm.triggered

    async def test_price_cross_up_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceCrossUp,
            condition=AlarmCondition.crossesAbove,
            target_value=50000,
        )
        self.service._alarms.append(alarm)
        await self.service.initialize()

        # Cross above
        await self.service.check_alarms("BTCUSDT", 51000, 49000, 51500, 50500, 1000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert alarm.triggered

    async def test_volume_spike_alarm(self):
        alarm = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.volumeSpike,
            condition=AlarmCondition.percentChange,
            target_value=10000,  # Volume threshold
        )
        self.service._alarms.append(alarm)
        await self.service.initialize()

        # Normal volume - should not trigger
        await self.service.check_alarms("BTCUSDT", 50000, 49000, 51000, 49500, 5000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert not alarm.triggered

        # High volume - should trigger
        await self.service.check_alarms("BTCUSDT", 50000, 49000, 51000, 49500, 15000)
        alarm = self.service.get_alarms_for_symbol("BTCUSDT")[0]
        assert alarm.triggered

    def test_get_active_alarms(self):
        alarm1 = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
            enabled=True,
        )
        alarm2 = PriceAlarm(
            id="alarm_2",
            symbol="BTCUSDT",
            type=AlarmType.priceBelow,
            condition=AlarmCondition.lessThan,
            target_value=40000,
            enabled=False,  # Disabled
        )
        alarm3 = PriceAlarm(
            id="alarm_3",
            symbol="ETHUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=3000,
            enabled=True,
            triggered=True,  # Already triggered
        )
        self.service._alarms.extend([alarm1, alarm2, alarm3])

        active = self.service.get_active_alarms()
        assert len(active) == 1  # Only alarm1 is active (enabled, not triggered)

    def test_get_triggered_alarms(self):
        alarm1 = PriceAlarm(
            id="alarm_1",
            symbol="BTCUSDT",
            type=AlarmType.priceAbove,
            condition=AlarmCondition.greaterThan,
            target_value=50000,
            triggered=True,
        )
        alarm2 = PriceAlarm(
            id="alarm_2",
            symbol="BTCUSDT",
            type=AlarmType.priceBelow,
            condition=AlarmCondition.lessThan,
            target_value=40000,
            triggered=False,
        )
        self.service._alarms.extend([alarm1, alarm2])

        triggered = self.service.get_triggered_alarms()
        assert len(triggered) == 1
        assert triggered[0].id == "alarm_1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])