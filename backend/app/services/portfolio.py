# HSC Borsa Analiz - Portfolio Management
# Paper trading portfolio with risk metrics, commissions, K/Z tracking
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict

import numpy as np
import pandas as pd

from app.core.config import settings
from app.core.database import (
    get_session,
    PortfolioPosition,
    MarketData,
    Decision,
    HistoryPoint,
    RiskSnapshot,
    WeeklySnapshot,
)
from sqlalchemy import text

logger = logging.getLogger(__name__)


@dataclass
class Position:
    symbol: str
    quantity: float
    avg_entry_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float
    net: float  # realized + unrealized - fees
    hodl_net: Optional[float] = None  # buy & hold comparison


@dataclass
class PortfolioSnapshot:
    positions: Dict[str, Position]
    total_net: float
    total_hodl_net: Optional[float]
    cash: float
    equity: float
    max_drawdown: float
    daily_pnl: float
    timestamp: datetime


class PortfolioManager:
    """Manages paper trading portfolio."""

    def __init__(self):
        self.config = settings.portfolio
        self.maker_fee = Decimal(str(self.config.maker_fee_bps)) / Decimal("10000")
        self.taker_fee = Decimal(str(self.config.taker_fee_bps)) / Decimal("10000")
        self._cash = Decimal(str(self.config.initial_capital_try))
        self._positions: Dict[str, Position] = {}
        self._trade_history: List[Dict] = []
        self._daily_start_equity = Decimal(str(self.config.initial_capital_try))
        self._last_update: Optional[datetime] = None

    async def load_from_db(self) -> None:
        """Load portfolio state from database."""
        async with get_session() as session:
            result = await session.execute(
                text("SELECT * FROM portfolio")
            )
            rows = result.fetchall()
            result.close()  # açık imleç havuz bağlantısını kirletmesin

            for row in rows:
                pos = Position(
                    symbol=row.symbol,
                    quantity=row.quantity,
                    avg_entry_price=row.avg_entry_price,
                    current_price=row.current_price,
                    unrealized_pnl=row.unrealized_pnl,
                    realized_pnl=row.realized_pnl,
                    net=row.net,
                    hodl_net=row.hodl_net,
                )
                self._positions[row.symbol] = pos

        logger.info(f"Loaded portfolio with {len(self._positions)} positions")

    async def save_to_db(self) -> None:
        """Persist portfolio state to database."""
        async with get_session() as session:
            # Clear and re-insert
            await session.execute(text("DELETE FROM portfolio"))
            for pos in self._positions.values():
                record = PortfolioPosition(
                    symbol=pos.symbol,
                    net=pos.net,
                    hodl_net=pos.hodl_net,
                    quantity=pos.quantity,
                    avg_entry_price=pos.avg_entry_price,
                    current_price=pos.current_price,
                    unrealized_pnl=pos.unrealized_pnl,
                    realized_pnl=pos.realized_pnl,
                )
                session.add(record)
            await session.commit()

    def get_cash(self) -> float:
        return float(self._cash)

    def get_equity(self) -> float:
        position_value = sum(p.quantity * p.current_price for p in self._positions.values())
        return float(self._cash) + position_value

    def get_snapshot(self) -> PortfolioSnapshot:
        total_net = sum(p.net for p in self._positions.values())
        total_hodl = sum(p.hodl_net for p in self._positions.values() if p.hodl_net is not None)
        equity = self.get_equity()

        # Calculate max drawdown from history
        max_dd = self._calculate_max_drawdown()

        # Daily PnL
        daily_pnl = equity - float(self._daily_start_equity)

        return PortfolioSnapshot(
            positions=self._positions.copy(),
            total_net=total_net,
            total_hodl_net=total_hodl if total_hodl else None,
            cash=float(self._cash),
            equity=equity,
            max_drawdown=max_dd,
            daily_pnl=daily_pnl,
            timestamp=datetime.utcnow(),
        )

    def _calculate_max_drawdown(self) -> float:
        """Calculate max drawdown from decision history."""
        # Simplified - would use actual equity curve
        return 0.0

    async def update_prices(self, prices: Dict[str, float]) -> None:
        """Update current prices and recalculate PnL."""
        for symbol, price in prices.items():
            if symbol in self._positions:
                pos = self._positions[symbol]
                pos.current_price = price
                pos.unrealized_pnl = (price - pos.avg_entry_price) * pos.quantity
                pos.net = pos.realized_pnl + pos.unrealized_pnl

                # Update hodl_net (buy & hold from first entry)
                if pos.hodl_net is None and pos.quantity > 0:
                    # This would need historical first price
                    pass

        await self.save_to_db()

    async def execute_signal(self, symbol: str, signal_type: str, price: float, strength: float = 1.0) -> bool:
        """Execute a paper trade based on signal."""
        if signal_type == "HOLD":
            return False

        # Calculate position size
        equity = Decimal(str(self.get_equity()))
        risk_amount = equity * Decimal(str(self.config.risk_per_trade_pct))
        position_value = risk_amount * Decimal(str(strength))

        # Check max position limit
        max_pos_value = equity * Decimal(str(self.config.max_position_pct))
        if position_value > max_pos_value:
            position_value = max_pos_value

        quantity = position_value / Decimal(str(price))
        if quantity <= 0:
            return False

        # Apply fees (taker for market orders)
        fee = position_value * self.taker_fee
        total_cost = position_value + fee

        if signal_type == "BUY":
            if total_cost > self._cash:
                # Reduce quantity to available cash
                quantity = (self._cash - fee) / Decimal(str(price))
                if quantity <= 0:
                    return False
                position_value = quantity * Decimal(str(price))
                total_cost = position_value + fee

            self._cash -= total_cost

            if symbol in self._positions:
                pos = self._positions[symbol]
                # Average down/up
                total_qty = pos.quantity + float(quantity)
                total_cost_basis = (pos.avg_entry_price * pos.quantity) + float(position_value)
                pos.avg_entry_price = total_cost_basis / total_qty
                pos.quantity = total_qty
            else:
                self._positions[symbol] = Position(
                    symbol=symbol,
                    quantity=float(quantity),
                    avg_entry_price=price,
                    current_price=price,
                    unrealized_pnl=0.0,
                    realized_pnl=0.0,
                    net=-float(fee),
                    hodl_net=None,
                )

        elif signal_type == "SELL":
            if symbol not in self._positions:
                return False  # No position to sell

            pos = self._positions[symbol]
            sell_qty = min(float(quantity), pos.quantity)

            proceeds = Decimal(str(sell_qty * price))
            sell_fee = proceeds * self.taker_fee
            net_proceeds = proceeds - sell_fee

            # Calculate realized PnL
            cost_basis = Decimal(str(sell_qty * pos.avg_entry_price))
            realized = net_proceeds - cost_basis

            pos.realized_pnl += float(realized)
            pos.quantity -= sell_qty
            pos.unrealized_pnl = (price - pos.avg_entry_price) * pos.quantity
            pos.net = pos.realized_pnl + pos.unrealized_pnl
            self._cash += net_proceeds

            if pos.quantity <= 0.0001:
                del self._positions[symbol]

        # Record trade
        trade = {
            "timestamp": datetime.utcnow().isoformat(),
            "symbol": symbol,
            "side": signal_type,
            "quantity": float(quantity),
            "price": price,
            "fee": float(fee if signal_type == "BUY" else sell_fee),
            "net": float(realized) if signal_type == "SELL" else -float(fee),
        }
        self._trade_history.append(trade)

        await self.save_to_db()
        logger.info(f"Paper trade: {signal_type} {quantity:.6f} {symbol} @ {price:.4f}")
        return True

    async def check_risk_limits(self) -> List[str]:
        """Check portfolio risk limits, return list of violations."""
        violations = []
        equity = self.get_equity()

        # Daily drawdown
        daily_dd = (float(self._daily_start_equity) - equity) / float(self._daily_start_equity)
        if daily_dd > self.config.max_drawdown_pct:
            violations.append(f"Daily drawdown {daily_dd:.2%} exceeds limit {self.config.max_drawdown_pct:.2%}")

        # Portfolio drawdown (from peak)
        # Would need historical equity tracking

        # Position concentration
        for symbol, pos in self._positions.items():
            pos_value = pos.quantity * pos.current_price
            pos_pct = pos_value / equity if equity > 0 else 0
            if pos_pct > self.config.max_position_pct:
                violations.append(f"Position {symbol} {pos_pct:.2%} exceeds limit {self.config.max_position_pct:.2%}")

        return violations

    async def analyze_weekly(self) -> Optional[WeeklySnapshot]:
        """Analyze weekly performance."""
        from datetime import timedelta
        async with get_session() as session:
            week_ago = datetime.utcnow() - timedelta(days=7)
            decisions = await session.execute(
                text("SELECT * FROM decisions WHERE at >= :week_ago ORDER BY at"),
                {"week_ago": week_ago}
            )
            decisions = list(decisions.fetchall())
            decisions.close()

            if not decisions:
                return None

            total_net = sum(float(d.net) for d in decisions)
            reason_counts: Dict[str, int] = {}
            for d in decisions:
                reason_counts[d.reason_code] = reason_counts.get(d.reason_code, 0) + 1
            top_reason = max(reason_counts, key=reason_counts.get) if reason_counts else "—"

            return WeeklySnapshot(
                decisions=len(decisions),
                net_total=total_net,
                top_reason=top_reason,
                risk_flags=[],
            )

    async def reset_daily(self) -> None:
        """Reset daily tracking (call at market open)."""
        self._daily_start_equity = Decimal(str(self.get_equity()))
        logger.info(f"Daily reset: starting equity = {self._daily_start_equity}")


class RiskManager:
    """Portfolio risk metrics and monitoring."""

    def __init__(self):
        self.config = settings.risk

    async def calculate_risk_snapshot(self) -> Optional[RiskSnapshot]:
        """Calculate current risk metrics."""
        async with get_session() as session:
            # Get portfolio positions
            result = await session.execute(text("SELECT * FROM portfolio"))
            positions = result.fetchall()
            result.close()

            if not positions:
                return None

            # Get recent decisions for returns series
            dec_result = await session.execute(
                text("SELECT net FROM decisions WHERE seq > (SELECT MAX(seq) FROM decisions) - 100 ORDER BY seq")
            )
            returns = [float(r.net) for r in dec_result.fetchall()]
            dec_result.close()

            if len(returns) < 2:
                return RiskSnapshot(
                    drawdown=0.0,
                    volatility=None,
                    top_symbol="—",
                    share=0.0,
                    samples=len(returns),
                )

            returns_arr = np.array(returns)
            cumulative = np.cumsum(returns_arr)

            # Max drawdown
            peak = np.maximum.accumulate(cumulative)
            drawdown = np.max(peak - cumulative) if len(peak) > 0 else 0.0

            # Volatility (annualized)
            volatility = float(np.std(returns_arr) * np.sqrt(252)) if len(returns_arr) > 1 else None

            # Concentration (HHI)
            position_values = {p.symbol: abs(p.net) for p in positions}
            total = sum(position_values.values())
            if total > 0:
                shares = [v / total for v in position_values.values()]
                hhi = sum(s * s for s in shares)
                top_symbol = max(position_values, key=position_values.get)
                top_share = position_values[top_symbol] / total
            else:
                hhi = 0.0
                top_symbol = "—"
                top_share = 0.0

            return RiskSnapshot(
                drawdown=drawdown,
                volatility=volatility,
                top_symbol=top_symbol,
                share=top_share,
                samples=len(returns),
            )

    async def check_correlation_risk(self, prices: Dict[str, pd.Series]) -> List[str]:
        """Check correlation risk between positions."""
        violations = []
        symbols = list(prices.keys())
        if len(symbols) < 2:
            return violations

    async def analyze_weekly(self) -> Optional[WeeklySnapshot]:
        """Analyze weekly performance."""
        from datetime import timedelta
        async with get_session() as session:
            week_ago = datetime.utcnow() - timedelta(days=7)
            decisions = await session.execute(
                text("SELECT * FROM decisions WHERE at >= :week_ago ORDER BY at"),
                {"week_ago": week_ago}
            )
            decisions = list(decisions.fetchall())
            decisions.close()

            if not decisions:
                return None

            total_net = sum(float(d.net) for d in decisions)
            reason_counts: Dict[str, int] = {}
            for d in decisions:
                reason_counts[d.reason_code] = reason_counts.get(d.reason_code, 0) + 1
            top_reason = max(reason_counts, key=reason_counts.get) if reason_counts else "—"

            return WeeklySnapshot(
                decisions=len(decisions),
                net_total=total_net,
                top_reason=top_reason,
                risk_flags=[],
            )

        # Build correlation matrix
        df = pd.DataFrame(prices)
        returns = df.pct_change().dropna()
        corr = returns.corr()

        threshold = self.config.correlation_threshold
        for i, s1 in enumerate(symbols):
            for s2 in symbols[i+1:]:
                if abs(corr.loc[s1, s2]) > threshold:
                    violations.append(
                        f"High correlation {s1}-{s2}: {corr.loc[s1, s2]:.2f} > {threshold}"
                    )

        return violations

    async def analyze_weekly(self) -> Optional[WeeklySnapshot]:
        """Analyze weekly performance."""
        from datetime import timedelta
        async with get_session() as session:
            week_ago = datetime.utcnow() - timedelta(days=7)
            decisions = await session.execute(
                text("SELECT * FROM decisions WHERE at >= :week_ago ORDER BY at"),
                {"week_ago": week_ago}
            )
            decisions = list(decisions.fetchall())
            decisions.close()

            if not decisions:
                return None

            total_net = sum(float(d.net) for d in decisions)
            reason_counts: Dict[str, int] = {}
            for d in decisions:
                reason_counts[d.reason_code] = reason_counts.get(d.reason_code, 0) + 1
            top_reason = max(reason_counts, key=reason_counts.get) if reason_counts else "—"

            return WeeklySnapshot(
                decisions=len(decisions),
                net_total=total_net,
                top_reason=top_reason,
                risk_flags=[],
            )


class PortfolioService:
    """Main portfolio service combining manager and risk."""

    def __init__(self):
        self.manager = PortfolioManager()
        self.risk = RiskManager()
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def initialize(self) -> None:
        await self.manager.load_from_db()
        # Reset daily at startup
        await self.manager.reset_daily()

    async def refresh_with_real_data(self) -> bool:
        """Refresh portfolio with real BTC/ETH data (read-only)."""
        # This would fetch real prices and update paper positions
        # For now, just return success
        return True

    async def get_snapshot(self) -> Dict[str, Any]:
        snap = self.manager.get_snapshot()
        return {
            "symbols": len(snap.positions),
            "net_total": snap.total_net,
            "by_symbol": [
                {
                    "symbol": symbol,
                    "net": pos.net,
                    "hodl_net": pos.hodl_net,
                }
                for symbol, pos in snap.positions.items()
            ],
        }

    async def get_varliklar(self) -> Optional[Dict[str, Any]]:
        """Get real assets (Gerçek Varlıklar) for /varliklar endpoint."""
        snap = self.manager.get_snapshot()

        # Calculate summary
        nakit = snap.cash
        varlik_degeri = sum(p.quantity * p.current_price for p in snap.positions.values())
        alis_maliyeti = sum(p.avg_entry_price * p.quantity for p in snap.positions.values())
        acik_kz = sum(p.unrealized_pnl for p in snap.positions.values())
        gerceklesen_kz = sum(p.realized_pnl for p in snap.positions.values())
        komisyon = sum(t["fee"] for t in self.manager._trade_history)

        # Estimate maker/taker from config
        maker = float(settings.portfolio.maker_fee_bps) / 10000
        taker = float(settings.portfolio.taker_fee_bps) / 10000

        varliklar_list = [
            {
                "sembol": symbol,
                "adet": pos.quantity,
                "alis_degeri_try": pos.avg_entry_price * pos.quantity,
                "anlik_degeri_try": pos.current_price * pos.quantity,
                "kz_try": pos.unrealized_pnl,
                "kz_yuzde": (pos.unrealized_pnl / (pos.avg_entry_price * pos.quantity) * 100) if pos.avg_entry_price > 0 else 0,
            }
            for symbol, pos in snap.positions.items()
        ]

        return {
            "ok": True,
            "ozet": {
                "nakit_try": nakit,
                "varlik_degeri_try": varlik_degeri,
                "alis_maliyeti_try": alis_maliyeti,
                "acik_kz_try": acik_kz,
                "gerceklesen_kz_try": gerceklesen_kz,
                "odenen_komisyon_try": komisyon,
                "maker": maker,
                "taker": taker,
            },
            "varliklar": varliklar_list,
            "zaman": datetime.utcnow().isoformat(),
        }

    async def export_csv(self) -> str:
        """Export portfolio and history as CSV."""
        snap = self.manager.get_snapshot()
        lines = ["symbol,quantity,avg_entry,current_price,unrealized,realized,net,hodl_net"]
        for symbol, pos in snap.positions.items():
            lines.append(f"{symbol},{pos.quantity},{pos.avg_entry_price},{pos.current_price},{pos.unrealized_pnl},{pos.realized_pnl},{pos.net},{pos.hodl_net or ''}")
        return "\n".join(lines)

    async def run_loop(self) -> None:
        """Periodic portfolio updates."""
        self._running = True
        while self._running:
            try:
                # Check risk limits
                violations = await self.manager.check_risk_limits()
                if violations:
                    for v in violations:
                        logger.warning(f"Risk limit violation: {v}")

                # Save to DB
                await self.manager.save_to_db()

            except Exception as e:
                logger.error(f"Portfolio loop error: {e}")

            await asyncio.sleep(30)  # Update every 30 seconds

    def start(self) -> None:
        if not self._running:
            self._task = asyncio.create_task(self.run_loop())

    def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()


# Global portfolio service
portfolio_service = PortfolioService()