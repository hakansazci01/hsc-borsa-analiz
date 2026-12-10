# HSC Borsa Analiz - Strategy Builder Tests (Note: Full implementation in Flutter app)
import pytest
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, List, Optional
from copy import copy

# Minimal mock classes for backend testing
# Note: Full VisualStrategyBuilder is implemented in the Flutter mobile app

class StrategyBlockType(str, Enum):
    ema_crossover = "ema_crossover"
    rsi_condition = "rsi_condition"
    bollinger_touch = "bollinger_touch"
    macd_crossover = "macd_crossover"
    price_action = "price_action"
    volume_spike = "volume_spike"
    breakout = "breakout"
    take_profit = "take_profit"
    stop_loss = "stop_loss"
    trailing_stop = "trailing_stop"
    time_exit = "time_exit"
    opposite_signal = "opposite_signal"
    trend_filter = "trend_filter"
    volatility_filter = "volatility_filter"
    time_filter = "time_filter"
    correlation_filter = "correlation_filter"
    position_size = "position_size"
    risk_per_trade = "risk_per_trade"
    max_positions = "max_positions"
    daily_loss_limit = "daily_loss_limit"

@dataclass
class StrategyBlock:
    id: str
    type: StrategyBlockType
    parameters: Dict[str, Any] = None
    position: tuple = (0, 0)

    def __post_init__(self):
        if self.parameters is None:
            self.parameters = {}

    def copy_with(self, **kwargs):
        new_block = copy(self)
        for k, v in kwargs.items():
            setattr(new_block, k, v)
        return new_block

    def to_json(self):
        return {
            "id": self.id,
            "type": self.type.value,
            "parameters": self.parameters,
            "position": {"x": self.position[0], "y": self.position[1]},
        }

    @classmethod
    def from_json(cls, data):
        return cls(
            id=data["id"],
            type=StrategyBlockType(data["type"]),
            parameters=data.get("parameters", {}),
            position=(data.get("position", {}).get("x", 0), data.get("position", {}).get("y", 0)),
        )

class StrategyConnection:
    def __init__(self, id: str, from_block_id: str, to_block_id: str, label: str = None):
        self.id = id
        self.from_block_id = from_block_id
        self.to_block_id = to_block_id
        self.label = label

    def to_json(self):
        return {
            "id": self.id,
            "from_block_id": self.from_block_id,
            "to_block_id": self.to_block_id,
            "label": self.label,
        }

class VisualStrategy:
    def __init__(self, id: str, name: str, symbol: str = "BTCUSDT", timeframe: str = "15m"):
        self.id = id
        self.name = name
        self.symbol = symbol
        self.timeframe = timeframe  # String, not enum
        self.blocks: List[StrategyBlock] = []
        self.connections: List[StrategyConnection] = []

    def copy_with(self, **kwargs):
        new = copy(self)
        for k, v in kwargs.items():
            setattr(new, k, v)
        return new

    def to_json(self):
        return {
            "id": self.id,
            "name": self.name,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "blocks": [b.to_json() for b in self.blocks],
            "connections": [c.to_json() for c in self.connections],
        }

    @classmethod
    def from_json(cls, data):
        strategy = cls(data["id"], data["name"], data.get("symbol", "BTCUSDT"), data.get("timeframe", "15m"))
        strategy.blocks = [StrategyBlock.from_json(b) for b in data.get("blocks", [])]
        strategy.connections = [StrategyConnection(**c) for c in data.get("connections", [])]
        return strategy


class TestStrategyBlock:
    def test_create_block(self):
        block = StrategyBlock(
            id="test_1",
            type=StrategyBlockType.ema_crossover,
            parameters={"fast": 12, "slow": 26},
        )
        assert block.id == "test_1"
        assert block.type == StrategyBlockType.ema_crossover
        assert block.parameters["fast"] == 12

    def test_block_copy(self):
        block = StrategyBlock(
            id="test_1",
            type=StrategyBlockType.rsi_condition,
            parameters={"period": 14},
            position=(100, 200),
        )
        copied = block.copy_with(parameters={"period": 21})
        assert copied.parameters["period"] == 21
        assert copied.position == (100, 200)
        assert copied.id == "test_1"

    def test_block_json(self):
        block = StrategyBlock(
            id="test_1",
            type=StrategyBlockType.take_profit,
            parameters={"percent": 2.5},
        )
        json_data = block.to_json()
        assert json_data["id"] == "test_1"
        assert json_data["type"] == "take_profit"
        assert json_data["parameters"]["percent"] == 2.5

        restored = StrategyBlock.from_json(json_data)
        assert restored.id == block.id
        assert restored.type == block.type
        assert restored.parameters == block.parameters


class TestStrategyConnection:
    def test_connection_json(self):
        conn = StrategyConnection(
            id="conn_1",
            from_block_id="block_1",
            to_block_id="block_2",
            label="entry",
        )
        json_data = conn.to_json()
        assert json_data["from_block_id"] == "block_1"
        assert json_data["to_block_id"] == "block_2"
        assert json_data["label"] == "entry"


class TestVisualStrategy:
    def test_create_strategy(self):
        strategy = VisualStrategy(
            id="strat_1",
            name="Test Strategy",
            symbol="BTCUSDT",
        )
        assert strategy.name == "Test Strategy"
        assert strategy.symbol == "BTCUSDT"
        assert len(strategy.blocks) == 0

    def test_add_block(self):
        strategy = VisualStrategy(id="strat_1", name="Test")
        block = StrategyBlock(id="block_1", type=StrategyBlockType.ema_crossover)
        strategy.blocks.append(block)
        assert len(strategy.blocks) == 1

    def test_add_connection(self):
        strategy = VisualStrategy(id="strat_1", name="Test")
        block1 = StrategyBlock(id="block_1", type=StrategyBlockType.ema_crossover)
        block2 = StrategyBlock(id="block_2", type=StrategyBlockType.take_profit)
        strategy.blocks.extend([block1, block2])

        conn = StrategyConnection(
            id="conn_1",
            from_block_id="block_1",
            to_block_id="block_2",
        )
        strategy.connections.append(conn)
        assert len(strategy.connections) == 1

    def test_strategy_copy(self):
        strategy = VisualStrategy(
            id="strat_1",
            name="Original",
            symbol="ETHUSDT",
        )
        block = StrategyBlock(id="block_1", type=StrategyBlockType.ema_crossover)
        strategy.blocks.append(block)

        copied = strategy.copy_with(name="Modified", symbol="BTCUSDT")
        assert copied.name == "Modified"
        assert copied.symbol == "BTCUSDT"
        assert copied.id == "strat_1"  # ID preserved
        assert len(copied.blocks) == 1

    def test_strategy_json(self):
        strategy = VisualStrategy(
            id="strat_1",
            name="Test Strategy",
            symbol="BTCUSDT",
            timeframe="h1",
        )
        block = StrategyBlock(
            id="block_1",
            type=StrategyBlockType.ema_crossover,
            parameters={"fast": 12, "slow": 26},
        )
        strategy.blocks.append(block)

        json_data = strategy.to_json()
        assert json_data["name"] == "Test Strategy"
        assert json_data["symbol"] == "BTCUSDT"
        assert json_data["timeframe"] == "h1"
        assert len(json_data["blocks"]) == 1

        restored = VisualStrategy.from_json(json_data)
        assert restored.name == strategy.name
        assert restored.symbol == strategy.symbol
        assert restored.timeframe == strategy.timeframe
        assert len(restored.blocks) == 1
        assert restored.blocks[0].type == StrategyBlockType.ema_crossover


if __name__ == "__main__":
    pytest.main([__file__, "-v"])