# HSC Borsa Analiz - Database Layer (SQLAlchemy + aiosqlite)
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional, List, Dict, Any
import json
import sqlalchemy as sa
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Text, Boolean, Index, ForeignKey,
    UniqueConstraint, select, func, desc, and_, or_
)
from sqlalchemy.ext.asyncio import (
    create_async_engine, AsyncSession, async_sessionmaker, AsyncEngine
)
from sqlalchemy.orm import declarative_base, relationship, Session
from sqlalchemy.dialects.sqlite import JSON

from app.core.config import settings

Base = declarative_base()


class Decision(Base):
    __tablename__ = "decisions"

    seq = Column(Integer, primary_key=True, autoincrement=True)
    reason_code = Column(String(64), nullable=False, index=True)
    fingerprint = Column(String(64), nullable=False, index=True)
    device = Column(String(32), nullable=False)
    status = Column(String(16), nullable=False)  # GO, NO-GO, PENDING
    net = Column(Float, default=0.0)
    at = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        Index("ix_decisions_fp_at", "fingerprint", "at"),
        Index("ix_decisions_device_at", "device", "at"),
    )


class HistoryPoint(Base):
    __tablename__ = "history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    at = Column(DateTime, default=datetime.utcnow, index=True)
    reason = Column(String(128), nullable=False)
    net = Column(Float, default=0.0)


class PortfolioPosition(Base):
    __tablename__ = "portfolio"

    symbol = Column(String(32), primary_key=True)
    net = Column(Float, default=0.0)
    hodl_net = Column(Float, nullable=True)
    quantity = Column(Float, default=0.0)
    avg_entry_price = Column(Float, default=0.0)
    current_price = Column(Float, default=0.0)
    unrealized_pnl = Column(Float, default=0.0)
    realized_pnl = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Trade(Base):
    """P0-14 — işlem/dolum kaydı: P&L'in TEK SQL kaynağı.

    Tek yazma yolu ``ui.trade_repo.record_fill/record_close``; bu model yalnız
    şemayı tanımlar (mevcut DDL yolu ``Base.metadata.create_all``).
    ``source_hash`` tekildir → aynı kapanış iki kez yazılamaz.
    """

    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    client_order_id = Column(String(64), nullable=True, index=True)
    venue = Column(String(16), nullable=False, default="BINANCE_TR")
    symbol = Column(String(32), nullable=False, index=True)
    side = Column(String(8), nullable=False)  # BUY / SELL
    qty = Column(Float, nullable=False, default=0.0)
    price = Column(Float, nullable=False, default=0.0)
    fee = Column(Float, nullable=False, default=0.0)
    fee_currency = Column(String(8), nullable=False, default="TRY")
    filled_at = Column(DateTime, nullable=True, index=True)
    closed_at = Column(DateTime, nullable=True, index=True)
    realized_pnl = Column(Float, nullable=True)
    status = Column(String(16), nullable=False, default="filled")
    engine = Column(String(32), nullable=False, default="tr_scalper")
    mode = Column(String(8), nullable=False, default="paper")
    source_hash = Column(String(64), nullable=False, unique=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("client_order_id", "closed_at", name="uq_trades_order_close"),
        Index("ix_trades_symbol_closed", "symbol", "closed_at"),
    )


class JournalEntry(Base):
    __tablename__ = "journal"

    id = Column(Integer, primary_key=True, autoincrement=True)
    at = Column(DateTime, default=datetime.utcnow, index=True)
    reason_code = Column(String(64), nullable=False)
    fingerprint = Column(String(64), nullable=False, index=True)
    net = Column(Float, default=0.0)
    evidence = Column(Text, nullable=True)  # JSON string
    verdict = Column(String(16), nullable=False)  # GO, NO-GO


class ParamVersion(Base):
    __tablename__ = "param_versions"

    version = Column(Integer, primary_key=True, autoincrement=True)
    sha256 = Column(String(64), nullable=False, unique=True, index=True)
    params = Column(JSON, nullable=False)  # Full parameter set
    at = Column(DateTime, default=datetime.utcnow, index=True)
    is_active = Column(Boolean, default=False)


class Experiment(Base):
    __tablename__ = "experiments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False)
    config_hash = Column(String(64), nullable=False)
    fingerprint = Column(String(64), nullable=False)
    criterion = Column(String(64), nullable=False)
    params = Column(JSON, nullable=False)  # Experiment parameters
    status = Column(String(16), default="planned")  # planned, running, completed
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class ExperimentEvidence(Base):
    __tablename__ = "experiment_evidence"

    id = Column(Integer, primary_key=True, autoincrement=True)
    experiment_id = Column(Integer, ForeignKey("experiments.id"), nullable=False, index=True)
    run_id = Column(String(64), nullable=False)
    at = Column(DateTime, default=datetime.utcnow)
    config_hash = Column(String(64), nullable=False)
    fingerprint = Column(String(64), nullable=False)
    data_window = Column(JSON, nullable=False)
    walk_forward = Column(JSON, nullable=False)
    trials = Column(Integer, default=0)
    net_after_fee = Column(Float, nullable=True)
    hodl_delta = Column(Float, nullable=True)
    dsr = Column(Float, nullable=True)
    pbo = Column(Float, nullable=True)
    oos_expectancy = Column(Float, nullable=True)
    trades = Column(Integer, default=0)
    max_drawdown_pct = Column(Float, nullable=True)
    verdict = Column(String(16), default="NO-GO")
    live_allowed = Column(Boolean, default=False)
    auto_run = Column(Boolean, default=False)
    filled_by = Column(String(32), nullable=True)
    notes = Column(Text, nullable=True)
    criterion = Column(String(64), nullable=False)

    experiment = relationship("Experiment", backref="evidence_entries")


class MarketData(Base):
    __tablename__ = "market_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False, index=True)
    source = Column(String(32), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, default=0.0)
    bid = Column(Float, nullable=True)
    ask = Column(Float, nullable=True)

    __table_args__ = (
        Index("ix_market_data_symbol_ts", "symbol", "timestamp"),
        Index("ix_market_data_source_ts", "source", "timestamp"),
    )


class Signal(Base):
    __tablename__ = "signals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), nullable=False, index=True)
    strategy = Column(String(64), nullable=False, index=True)
    signal_type = Column(String(16), nullable=False)  # BUY, SELL, HOLD
    strength = Column(Float, default=1.0)  # 0.0 - 1.0
    price = Column(Float, nullable=False)
    at = Column(DateTime, default=datetime.utcnow, index=True)
    signal_metadata = Column(JSON, nullable=True)  # Strategy-specific data

    __table_args__ = (
        Index("ix_signals_symbol_at", "symbol", "at"),
        Index("ix_signals_strategy_at", "strategy", "at"),
    )


class PerformanceMetric(Base):
    __tablename__ = "performance_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    metric_type = Column(String(32), nullable=False, index=True)  # render, verify, ws_latency
    value_seconds = Column(Float, nullable=False)
    at = Column(DateTime, default=datetime.utcnow, index=True)
    metric_metadata = Column(JSON, nullable=True)


class GoGapEntry(Base):
    __tablename__ = "go_gap"

    id = Column(Integer, primary_key=True, autoincrement=True)
    criterion = Column(String(64), nullable=False)
    threshold = Column(Float, nullable=False)
    current_value = Column(Float, nullable=False)
    passed = Column(Boolean, default=False)
    evidence_entered = Column(Boolean, default=False)
    evidence_verified = Column(Boolean, default=False)
    at = Column(DateTime, default=datetime.utcnow, index=True)


class InstallBridgeToken(Base):
    __tablename__ = "install_bridge_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token = Column(String(64), nullable=False, unique=True, index=True)
    target = Column(String(16), nullable=False)  # mobile, windows
    phone = Column(String(32), nullable=True)
    sha256 = Column(String(64), nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    used = Column(Boolean, default=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class MobileAuthToken(Base):
    __tablename__ = "mobile_auth_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)
    failed_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime, nullable=True)


class DataReliabilityRecord(Base):
    __tablename__ = "data_reliability"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timeframe = Column(String(16), nullable=False)
    symbol = Column(String(32), nullable=False)
    expected_updates = Column(Integer, default=0)
    actual_updates = Column(Integer, default=0)
    max_delay_sec = Column(Float, default=0.0)
    problems = Column(Integer, default=0)
    at = Column(DateTime, default=datetime.utcnow, index=True)


class RiskSnapshot(Base):
    __tablename__ = "risk_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    drawdown = Column(Float, default=0.0)
    volatility = Column(Float, nullable=True)
    top_symbol = Column(String(32), nullable=False, default="—")
    share = Column(Float, default=0.0)
    samples = Column(Integer, default=0)
    at = Column(DateTime, default=datetime.utcnow, index=True)


class WeeklySnapshot(Base):
    __tablename__ = "weekly_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    decisions = Column(Integer, default=0)
    net_total = Column(Float, nullable=True)
    top_reason = Column(String(64), default="—")
    risk_flags = Column(JSON, default=[])
    at = Column(DateTime, default=datetime.utcnow, index=True)


# Engine and session management
_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker] = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        db_path = settings.database.path
        if db_path == ":memory:":
            # Use in-memory database
            _engine = create_async_engine(
                "sqlite+aiosqlite:///:memory:",
                echo=settings.database.echo,
                pool_pre_ping=True,
            )
        else:
            # Use file-based database for persistence
            db_path = settings.database.path
            import os
            db_dir = os.path.dirname(db_path)
            if db_dir:
                os.makedirs(db_dir, exist_ok=True)
            _engine = create_async_engine(
                f"sqlite+aiosqlite:///{db_path}",
                echo=settings.database.echo,
                pool_pre_ping=True,
            )
    return _engine


def get_session_factory() -> async_sessionmaker:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get database session with automatic commit/rollback.

    Salt-okunur oturumda commit YAPILMAZ (rollback): açık SELECT imleci
    varken commit, aiosqlite'da "SQL statements in progress" hatası verip
    havuz bağlantısını kirletiyordu (2026-12-08 sözleşme testi). Tüm
    yazıcılar zaten açık ``session.commit()`` yapıyor; burada yalnızca
    yarım kalmış iş (new/dirty/deleted) varsa commit edilir.
    """
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            if session.new or session.dirty or session.deleted:
                await session.commit()
            else:
                await session.rollback()
        except Exception:
            await session.rollback()
            raise


def _add_missing_columns(sync_conn) -> None:
    """Mevcut tablolara eksik kolonları EKLE (create_all kolon eklemez).

    Eski şemalı veritabanında yeni kolon sorgulayan uçlar
    ``no such column`` ile 500 veriyordu (2026-12-08). Yalnızca ADD COLUMN;
    hiçbir şey silinmez/değiştirilmez.
    """
    inspector = sa.inspect(sync_conn)
    existing = set(inspector.get_table_names())
    for table in Base.metadata.sorted_tables:
        if table.name not in existing:
            continue
        cols = {c["name"] for c in inspector.get_columns(table.name)}
        for col in table.columns:
            if col.name in cols:
                continue
            try:
                type_sql = col.type.compile(dialect=sync_conn.dialect)
            except Exception:
                type_sql = "TEXT"
            default_sql = ""
            default = getattr(col, "default", None)
            arg = getattr(default, "arg", None) if default is not None else None
            if isinstance(arg, bool):
                default_sql = f" DEFAULT {1 if arg else 0}"
            elif isinstance(arg, (int, float)):
                default_sql = f" DEFAULT {arg!r}"
            elif isinstance(arg, str):
                default_sql = " DEFAULT '" + arg.replace("'", "''") + "'"
            sync_conn.execute(sa.text(
                f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" '
                f"{type_sql}{default_sql}"))


async def init_db() -> None:
    """Initialize database tables (eksik kolonlar da tamamlanır)."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_missing_columns)


async def close_db() -> None:
    """Close database connections."""
    global _engine, _session_factory
    if _engine:
        await _engine.dispose()
        _engine = None
    _session_factory = None


# Helper functions for common queries
async def get_latest_decisions(limit: int = 5) -> List[Decision]:
    async with get_session() as session:
        result = await session.execute(
            select(Decision).order_by(desc(Decision.seq)).limit(limit)
        )
        rows = list(result.scalars().all())
        result.close()  # açık imleç havuz bağlantısını kirletmesin
        return rows


async def get_history_points(limit: int = 30) -> List[HistoryPoint]:
    async with get_session() as session:
        result = await session.execute(
            select(HistoryPoint).order_by(desc(HistoryPoint.at)).limit(limit)
        )
        rows = list(result.scalars().all())
        result.close()
        return rows


async def get_portfolio_snapshot() -> Dict[str, Any]:
    async with get_session() as session:
        res = await session.execute(select(PortfolioPosition))
        positions = list(res.scalars().all())
        res.close()

        symbols = len(positions)
        net_total = sum(p.net for p in positions)
        by_symbol = [
            {
                "symbol": p.symbol,
                "net": p.net,
                "hodl_net": p.hodl_net,
            }
            for p in positions
        ]
        return {
            "symbols": symbols,
            "net_total": net_total,
            "by_symbol": by_symbol,
        }


async def get_risk_snapshot() -> Optional[Dict[str, Any]]:
    async with get_session() as session:
        res = await session.execute(select(PortfolioPosition))
        positions = list(res.scalars().all())
        res.close()

        if not positions:
            return None

        net_values = [p.net for p in positions]
        total_net = sum(net_values)

        if total_net == 0:
            return None

        # Calculate drawdown
        peak = 0.0
        max_dd = 0.0
        running = 0.0
        for n in net_values:
            running += n
            if running > peak:
                peak = running
            dd = (peak - running) / peak if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd

        # Concentration (HHI)
        shares = [abs(n) / sum(abs(v) for v in net_values) for n in net_values]
        hhi = sum(s * s for s in shares)
        top_idx = shares.index(max(shares))
        top_symbol = positions[top_idx].symbol
        top_share = shares[top_idx]

        return {
            "max_drawdown": max_dd * total_net if total_net > 0 else 0.0,
            "volatility": None,  # Would need returns series
            "concentration": {"symbol": top_symbol, "share": top_share},
            "samples": len(net_values),
        }


async def get_weekly_snapshot() -> Optional[Dict[str, Any]]:
    from datetime import timedelta
    async with get_session() as session:
        week_ago = datetime.now(timezone.utc) - timedelta(days=7)
        decisions = await session.execute(
            select(Decision).where(Decision.at >= week_ago).order_by(Decision.at)
        )
        decisions = list(decisions.scalars().all())
        decisions.close()

        if not decisions:
            return None

        total_net = sum(d.net for d in decisions)
        reason_counts: Dict[str, int] = {}
        for d in decisions:
            reason_counts[d.reason_code] = reason_counts.get(d.reason_code, 0) + 1
        top_reason = max(reason_counts, key=reason_counts.get) if reason_counts else "—"

        return {
            "decisions": len(decisions),
            "net_total": total_net,
            "top_reasons": [{"reason": top_reason, "count": reason_counts[top_reason]}],
            "risk_flags": [],
        }


async def get_overview() -> Optional[Dict[str, Any]]:
    async with get_session() as session:
        # Get latest decision
        res = await session.execute(
            select(Decision).order_by(desc(Decision.seq)).limit(1)
        )
        latest_dec = res.scalar_one_or_none()
        res.close()

        # Get risk
        risk = await get_risk_snapshot()

        # Get regressions (simplified)
        regressions = []  # Would come from param_versions comparison

        return {
            "freshness": "TAZE",
            "drawdown": risk.get("max_drawdown") if risk else None,
            "last_net": latest_dec.net if latest_dec else None,
            "last_reason": latest_dec.reason_code if latest_dec else "",
            "regressions": regressions,
        }


async def get_daily_digest() -> Dict[str, Any]:
    from datetime import timedelta
    async with get_session() as session:
        day_ago = datetime.now(timezone.utc) - timedelta(days=1)
        decisions = await session.execute(
            select(Decision).where(Decision.at >= day_ago)
        )
        decisions = list(decisions.scalars().all())
        decisions.close()

        nogo_count = sum(1 for d in decisions if d.status == "NO-GO")
        total_net = sum(d.net for d in decisions)
        reason_counts: Dict[str, int] = {}
        for d in decisions:
            reason_counts[d.reason_code] = reason_counts.get(d.reason_code, 0) + 1
        top_reason = max(reason_counts, key=reason_counts.get) if reason_counts else "—"

        return {
            "verdict": "NO-GO",
            "decisions": len(decisions),
            "nogo_count": nogo_count,
            "net_total": total_net,
            "top_reason": top_reason,
        }