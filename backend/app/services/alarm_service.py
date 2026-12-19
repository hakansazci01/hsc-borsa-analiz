# HSC Borsa Analiz - Alarm Service
# Price alerts, indicator alerts, risk alerts with local notifications
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import json

from app.core.config import settings
from app.ws.manager import manager

logger = logging.getLogger(__name__)


class AlarmType(str, Enum):
    priceAbove = "price_above"
    priceBelow = "price_below"
    priceCrossUp = "price_cross_up"
    priceCrossDown = "price_cross_down"
    indicatorCross = "indicator_cross"
    rsiOverbought = "rsi_overbought"
    rsiOversold = "rsi_oversold"
    macdCross = "macd_cross"
    bollingerTouch = "bollinger_touch"
    volumeSpike = "volume_spike"
    riskLimit = "risk_limit"
    drawdownLimit = "drawdown_limit"
    connectionLost = "connection_lost"
    strategySignal = "strategy_signal"


class AlarmCondition(str, Enum):
    greaterThan = "greater_than"
    lessThan = "less_than"
    crossesAbove = "crosses_above"
    crossesBelow = "crosses_below"
    equals = "equals"
    percentChange = "percent_change"


class AlarmSeverity(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class AlarmEventType(str, Enum):
    added = "added"
    removed = "removed"
    updated = "updated"
    triggered = "triggered"


@dataclass
class PriceAlarm:
    id: str
    symbol: str
    type: AlarmType
    condition: AlarmCondition
    target_value: float
    secondary_value: Optional[float] = None
    severity: AlarmSeverity = AlarmSeverity.warning
    enabled: bool = True
    triggered: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)
    triggered_at: Optional[datetime] = None
    note: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "type": self.type.value,
            "condition": self.condition.value,
            "target_value": self.target_value,
            "secondary_value": self.secondary_value,
            "severity": self.severity.value,
            "enabled": self.enabled,
            "triggered": self.triggered,
            "triggered_at": self.triggered_at.isoformat() if self.triggered_at else None,
            "note": self.note,
            "metadata": self.metadata,
        }

    def copy_with(self, **kwargs) -> "PriceAlarm":
        """Create a copy with updated fields."""
        from dataclasses import replace
        return replace(self, **kwargs)

    def to_json(self) -> Dict[str, Any]:
        return self.to_dict()

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "PriceAlarm":
        return cls(
            id=data["id"],
            symbol=data["symbol"],
            type=AlarmType(data["type"]),
            condition=AlarmCondition(data["condition"]),
            target_value=data["target_value"],
            secondary_value=data.get("secondary_value"),
            severity=AlarmSeverity(data.get("severity", "warning")),
            enabled=data.get("enabled", True),
            triggered=data.get("triggered", False),
            triggered_at=datetime.fromisoformat(data["triggered_at"]) if data.get("triggered_at") else None,
            note=data.get("note"),
            metadata=data.get("metadata", {}),
        )


class AlarmService:
    """Manages price, indicator, and risk alarms."""

    def __init__(self):
        self._alarms: List[PriceAlarm] = []
        self._ws_client = None
        self._chart_service = None
        self._initialized = False

    async def initialize(self, ws_client=None, chart_service=None):
        """Initialize the alarm service."""
        self._ws_client = ws_client
        self._chart_service = chart_service
        self._initialized = True
        logger.info("Alarm service initialized")

    # Alarm management
    async def add_alarm(self, alarm: PriceAlarm) -> None:
        """Add a new alarm."""
        self._alarms.append(alarm)
        logger.info(f"Added alarm: {alarm.id} for {alarm.symbol}")

    async def remove_alarm(self, alarm_id: str) -> bool:
        """Remove an alarm by ID."""
        for i, alarm in enumerate(self._alarms):
            if alarm.id == alarm_id:
                self._alarms.pop(i)
                logger.info(f"Removed alarm: {alarm_id}")
                return True
        return False

    async def update_alarm(self, alarm: PriceAlarm) -> bool:
        """Update an existing alarm."""
        for i, existing in enumerate(self._alarms):
            if existing.id == alarm.id:
                self._alarms[i] = alarm
                return True
        return False

    async def toggle_alarm(self, alarm_id: str, enabled: bool) -> bool:
        """Enable or disable an alarm."""
        for alarm in self._alarms:
            if alarm.id == alarm_id:
                alarm.enabled = enabled
                return True
        return False

    async def reset_alarm(self, alarm_id: str) -> bool:
        """Reset a triggered alarm."""
        for alarm in self._alarms:
            if alarm.id == alarm_id:
                alarm.triggered = False
                alarm.triggered_at = None
                return True
        return False

    def get_alarms_for_symbol(self, symbol: str) -> List[PriceAlarm]:
        """Get all alarms for a symbol."""
        return [a for a in self._alarms if a.symbol == symbol]

    def get_active_alarms(self) -> List[PriceAlarm]:
        """Get all active (enabled, not triggered) alarms."""
        return [a for a in self._alarms if a.enabled and not a.triggered]

    def get_triggered_alarms(self) -> List[PriceAlarm]:
        """Get all triggered alarms."""
        return [a for a in self._alarms if a.triggered]

    def get_all_alarms(self) -> List[PriceAlarm]:
        """Get all alarms."""
        return self._alarms.copy()

    # Alarm checking
    async def _check_price_alarms(self, symbol: str, price: float, open_: float, high: float, low: float, volume: float) -> None:
        """Check price-based alarms for a symbol."""
        relevant = [
            a for a in self._alarms
            if a.symbol == symbol and a.enabled and not a.triggered
            and a.type in (AlarmType.priceAbove, AlarmType.priceBelow, AlarmType.priceCrossUp, AlarmType.priceCrossDown)
        ]

        for alarm in relevant:
            should_trigger = False
            message = ""

            if alarm.type == AlarmType.priceAbove:
                if alarm.condition == AlarmCondition.greaterThan and price > alarm.target_value:
                    should_trigger = True
                    message = f"{symbol} fiyatı {alarm.target_value:,.2f} seviyesini yukarı kırdı: {price:,.2f}"
                elif alarm.condition == AlarmCondition.crossesAbove and price > alarm.target_value:
                    should_trigger = True
                    message = f"{symbol} fiyatı {alarm.target_value:,.2f} seviyesini yukarı yönlü kırdı"

            elif alarm.type == AlarmType.priceBelow:
                if alarm.condition == AlarmCondition.lessThan and price < alarm.target_value:
                    should_trigger = True
                    message = f"{symbol} fiyatı {alarm.target_value:,.2f} seviyesini aşağı kırdı: {price:,.2f}"
                elif alarm.condition == AlarmCondition.crossesBelow and price < alarm.target_value:
                    should_trigger = True
                    message = f"{symbol} fiyatı {alarm.target_value:,.2f} seviyesini aşağı yönlü kırdı"

            elif alarm.type == AlarmType.priceCrossUp:
                if price > alarm.target_value:
                    should_trigger = True
                    message = f"{symbol} fiyatı {alarm.target_value:,.2f} seviyesini yukarı yönlü kırdı"

            elif alarm.type == AlarmType.priceCrossDown:
                if price < alarm.target_value:
                    should_trigger = True
                    message = f"{symbol} fiyatı {alarm.target_value:,.2f} seviyesini aşağı yönlü kırdı"

            if should_trigger:
                await self._trigger_alarm(alarm, message, price)

    async def _check_volume_alarm(self, symbol: str, price: float, volume: float) -> None:
        """Check volume spike alarm."""
        relevant = [
            a for a in self._alarms
            if a.symbol == symbol and a.enabled and not a.triggered
            and a.type == AlarmType.volumeSpike
        ]

        for alarm in relevant:
            if volume > alarm.target_value:
                await self._trigger_alarm(
                    alarm,
                    f"{symbol} hacmi anormal seviyeye çıktı: {volume:,.0f}",
                    price
                )

    async def _check_indicator_alarms(self, symbol: str, price: float, indicators: Dict[str, Any]) -> None:
        """Check indicator-based alarms (RSI, MACD, Bollinger)."""
        # This would integrate with chart_service indicators
        pass

    async def _trigger_alarm(self, alarm: PriceAlarm, message: str, current_price: float) -> None:
        """Trigger an alarm and send notification."""
        alarm.triggered = True
        alarm.triggered_at = datetime.now(timezone.utc)
        alarm.metadata = {**alarm.metadata, "trigger_price": current_price}

        logger.warning(f"ALARM TRIGGERED: {alarm.id} - {message}")

        # Send WebSocket notification to mobile devices
        if self._ws_client:
            try:
                await manager.broadcast(
                    action="alarm_triggered",
                    target="alarms",
                    payload={
                        "alarm": alarm.to_dict(),
                        "message": message,
                        "symbol": alarm.symbol,
                    }
                )
            except Exception as e:
                logger.error(f"Failed to send alarm notification: {e}")

    # Public method to check alarms from price updates
    async def check_alarms(self, symbol: str, price: float, open_: float, high: float, low: float, volume: float) -> None:
        """Check all alarms for a symbol given new price data."""
        if not self._initialized:
            return

        await self._check_price_alarms(symbol, price, open_, high, low, volume)
        await self._check_volume_alarm(symbol, price, volume)
        # Indicator alarms would be checked here with chart_service data


# Global alarm service instance
alarm_service = AlarmService()