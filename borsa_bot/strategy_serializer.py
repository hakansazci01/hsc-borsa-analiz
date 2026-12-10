#!/usr/bin/env python3
"""
Strategy Serializer - Import/Export/Validate strategy definitions.

Supports JSON schema validation, version migration, and marketplace packaging.
"""

from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft7Validator

from borsa_bot.config import BASE_DIR


SCHEMA_PATH = BASE_DIR / "borsa_bot" / "strategy_schema.json"
STRATEGIES_DIR = BASE_DIR / "strategies"


class StrategyValidationError(Exception):
    """Strategy validation error."""
    def __init__(self, message: str, errors: list[dict] | None = None):
        super().__init__(message)
        self.errors = errors or []


class StrategySerializer:
    """Handle strategy serialization, validation, and versioning."""
    
    def __init__(self, schema_path: Path | None = None):
        self.schema_path = schema_path or SCHEMA_PATH
        self._schema: dict | None = None
        self._validator: Draft7Validator | None = None
    
    def _load_schema(self) -> dict:
        """Load and cache JSON schema."""
        if self._schema is None:
            with open(self.schema_path, "r", encoding="utf-8") as f:
                self._schema = json.load(f)
            self._validator = Draft7Validator(self._schema)
        return self._schema
    
    def validate(self, strategy: dict[str, Any]) -> tuple[bool, list[dict]]:
        """
        Validate strategy against schema.
        Returns (is_valid, list_of_errors).
        """
        self._load_schema()
        errors = []
        for error in self._validator.iter_errors(strategy):
            errors.append({
                "path": ".".join(str(p) for p in error.path),
                "message": error.message,
                "validator": error.validator,
                "validator_value": error.validator_value,
            })
        return len(errors) == 0, errors
    
    def validate_or_raise(self, strategy: dict[str, Any]) -> None:
        """Validate strategy, raise StrategyValidationError if invalid."""
        is_valid, errors = self.validate(strategy)
        if not is_valid:
            raise StrategyValidationError(
                f"Strategy validation failed: {len(errors)} error(s)",
                errors
            )
    
    def serialize(self, strategy: dict[str, Any], pretty: bool = True) -> str:
        """Serialize strategy to JSON string."""
        self.validate_or_raise(strategy)
        indent = 2 if pretty else None
        return json.dumps(strategy, indent=indent, ensure_ascii=False, sort_keys=True)
    
    def deserialize(self, json_str: str) -> dict[str, Any]:
        """Deserialize JSON string to strategy dict."""
        strategy = json.loads(json_str)
        self.validate_or_raise(strategy)
        return strategy
    
    def save_to_file(self, strategy: dict[str, Any], filepath: Path | str) -> Path:
        """Save strategy to file."""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        content = self.serialize(strategy)
        path.write_text(content, encoding="utf-8")
        return path
    
    def load_from_file(self, filepath: Path | str) -> dict[str, Any]:
        """Load strategy from file."""
        path = Path(filepath)
        content = path.read_text(encoding="utf-8")
        return self.deserialize(content)
    
    def create_strategy(
        self,
        name: str,
        version: str,
        author: str,
        strategy_type: str,
        parameters: dict[str, Any],
        risk_limits: dict[str, Any],
        description: str = "",
        entry_rules: dict | None = None,
        exit_rules: dict | None = None,
        metadata: dict | None = None,
    ) -> dict[str, Any]:
        """Create a new strategy dict with defaults."""
        now = datetime.now(timezone.utc).isoformat()
        return {
            "name": name,
            "version": version,
            "author": author,
            "description": description,
            "strategy_type": strategy_type,
            "parameters": parameters,
            "risk_limits": risk_limits,
            "entry_rules": entry_rules or {},
            "exit_rules": exit_rules or {},
            "metadata": {
                "created_at": now,
                "updated_at": now,
                "tags": [],
                "category": "moderate",
                **(metadata or {}),
            },
        }
    
    def compute_hash(self, strategy: dict[str, Any]) -> str:
        """Compute deterministic hash of strategy (excluding metadata timestamps)."""
        # Create a copy without volatile metadata
        stable = {k: v for k, v in strategy.items() if k != "metadata"}
        stable["metadata"] = {k: v for k, v in strategy.get("metadata", {}).items() 
                              if k not in ("created_at", "updated_at")}
        content = json.dumps(stable, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def migrate(self, strategy: dict[str, Any]) -> dict[str, Any]:
        """Migrate strategy to latest schema version."""
        # Future: handle version migrations
        return strategy
    
    def package_for_marketplace(
        self,
        strategy: dict[str, Any],
        include_backtest: bool = True,
        author_info: dict | None = None,
    ) -> dict[str, Any]:
        """Package strategy for marketplace sharing."""
        self.validate_or_raise(strategy)
        
        pkg = {
            "schema_version": "1.0.0",
            "strategy": strategy,
            "package_hash": self.compute_hash(strategy),
            "packaged_at": datetime.now(timezone.utc).isoformat(),
        }
        
        if author_info:
            pkg["author_info"] = {
                "name": author_info.get("name"),
                "handle": author_info.get("handle"),
                "verified": author_info.get("verified", False),
            }
        
        if not include_backtest:
            pkg["strategy"] = {k: v for k, v in strategy.items() if k != "metadata"}
        
        return pkg
    
    def list_local_strategies(self, directory: Path | None = None) -> list[dict[str, Any]]:
        """List all valid strategy files in directory."""
        dir_path = directory or STRATEGIES_DIR
        if not dir_path.exists():
            return []
        
        strategies = []
        for filepath in dir_path.glob("*.json"):
            try:
                strategy = self.load_from_file(filepath)
                strategies.append({
                    "filepath": str(filepath),
                    "name": strategy.get("name"),
                    "version": strategy.get("version"),
                    "author": strategy.get("author"),
                    "strategy_type": strategy.get("strategy_type"),
                    "hash": self.compute_hash(strategy),
                })
            except Exception:
                pass  # Skip invalid files
        return strategies


# Convenience functions

def validate_strategy(strategy: dict[str, Any]) -> tuple[bool, list[dict]]:
    """Quick validation function."""
    serializer = StrategySerializer()
    return serializer.validate(strategy)


def load_strategy(filepath: Path | str) -> dict[str, Any]:
    """Quick load function."""
    serializer = StrategySerializer()
    return serializer.load_from_file(filepath)


def save_strategy(strategy: dict[str, Any], filepath: Path | str) -> Path:
    """Quick save function."""
    serializer = StrategySerializer()
    return serializer.save_to_file(strategy, filepath)


# Example strategy templates

GRID_STRATEGY_TEMPLATE = {
    "name": "My Grid Strategy",
    "version": "1.0.0",
    "author": "trader",
    "description": "Classic grid trading with fixed spacing",
    "strategy_type": "grid",
    "parameters": {
        "grid_spacing_pct": 1.5,
        "grid_levels": 10,
        "base_quantity": 0.01,
        "recenter_enabled": True,
        "recenter_threshold_pct": 5.0,
    },
    "risk_limits": {
        "max_position_size": 0.1,
        "max_drawdown_pct": 15,
        "max_daily_loss_pct": 5,
        "max_leverage": 1,
        "allowed_symbols": ["BTC/USDT", "ETH/USDT"],
    },
    "entry_rules": {
        "indicators": ["price_levels"],
        "conditions": ["price_at_grid_level"],
        "timeframes": ["5m", "15m"]
    },
    "exit_rules": {
        "take_profit_pct": 1.5,
        "stop_loss_pct": 10,
        "max_hold_bars": 1000
    },
    "metadata": {
        "category": "moderate",
        "tags": ["grid", "mean_reversion", "spot"],
        "exchange": "binance_tr",
        "asset_class": "crypto"
    }
}


DCA_STRATEGY_TEMPLATE = {
    "name": "My DCA Strategy",
    "version": "1.0.0",
    "author": "trader",
    "description": "Dollar-cost averaging with RSI filter",
    "strategy_type": "dca",
    "parameters": {
        "interval_hours": 24,
        "base_amount_usdt": 100,
        "rsi_period": 14,
        "rsi_buy_threshold": 40,
        "max_multiplier": 3.0,
    },
    "risk_limits": {
        "max_position_size": 0.2,
        "max_drawdown_pct": 20,
        "max_daily_loss_pct": 3,
        "max_leverage": 1,
        "allowed_symbols": ["BTC/USDT", "ETH/USDT", "BNB/USDT"],
    },
    "entry_rules": {
        "indicators": ["RSI"],
        "conditions": ["rsi_below_threshold"],
        "timeframes": ["1h", "4h"]
    },
    "exit_rules": {
        "take_profit_pct": 15,
        "trailing_stop_pct": 5,
        "max_hold_bars": 5000
    },
    "metadata": {
        "category": "conservative",
        "tags": ["dca", "long_term", "accumulation"],
        "exchange": "binance_tr",
        "asset_class": "crypto"
    }
}


CRASH_BID_STRATEGY_TEMPLATE = {
    "name": "My Crash Bid Strategy",
    "version": "1.0.0",
    "author": "trader",
    "description": "Aggressive bid placement during flash crashes",
    "strategy_type": "crash_bid",
    "parameters": {
        "crash_threshold_pct": -8.0,
        "bid_levels": 5,
        "bid_spacing_pct": 2.0,
        "quantity_per_level": 0.005,
        "cooldown_hours": 4,
    },
    "risk_limits": {
        "max_position_size": 0.05,
        "max_drawdown_pct": 30,
        "max_daily_loss_pct": 10,
        "max_leverage": 1,
        "allowed_symbols": ["BTC/USDT", "ETH/USDT"],
    },
    "entry_rules": {
        "indicators": ["price_change_pct", "volume_spike"],
        "conditions": ["crash_detected", "volume_above_avg"],
        "timeframes": ["1m", "5m"]
    },
    "exit_rules": {
        "take_profit_pct": 5,
        "stop_loss_pct": 15,
        "max_hold_bars": 200
    },
    "metadata": {
        "category": "aggressive",
        "tags": ["crash", "mean_reversion", "high_risk"],
        "exchange": "binance_tr",
        "asset_class": "crypto"
    }
}
