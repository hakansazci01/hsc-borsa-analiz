#!/usr/bin/env python3
"""
HSC Borsa Analiz - Database Initialization Script
Creates all tables and inserts initial data.
"""
import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.core.database import init_db, get_session, ParamVersion, Experiment
from datetime import datetime


async def seed_initial_data():
    """Seed database with initial configuration."""
    async with get_session() as session:
        # Check if param version exists
        result = await session.execute("SELECT COUNT(*) FROM param_versions")
        count = result.scalar() or 0

        if count == 0:
            # Insert default param version
            default_params = ParamVersion(
                sha256="initial_default_v1",
                params={
                    "symbol": "BTCUSDT",
                    "strategy": "trend_follow",
                    "params": {
                        "fast_ema": 12,
                        "slow_ema": 26,
                        "rsi_period": 14,
                        "rsi_oversold": 30,
                        "rsi_overbought": 70,
                    },
                    "metrics": {
                        "dsr": 0.0,
                        "pbo": 0.5,
                        "oos_expectancy": 0.0,
                        "sharpe": 0.0,
                        "max_drawdown": 0.0,
                        "trades": 0,
                    },
                },
                is_active=True,
            )
            session.add(default_params)

            # Insert default experiment plan
            default_exp = Experiment(
                name="Default GO/NO-GO Criteria",
                config_hash="initial_default_v1",
                fingerprint="initial_default_v1",
                criterion="min_dsr",
                params={
                    "train_window_days": 252,
                    "test_window_days": 63,
                    "step_days": 21,
                    "min_trades": 30,
                },
                status="planned",
            )
            session.add(default_exp)

            await session.commit()
            print("✓ Initial data seeded")
        else:
            print("✓ Data already exists, skipping seed")


async def main():
    print("=" * 50)
    print("HSC Borsa Analiz - Database Initialization")
    print("=" * 50)

    print(f"\nDatabase: {settings.database.path}")
    print(f"Server: {settings.server.host}:{settings.server.port}")

    print("\n[1/2] Creating tables...")
    await init_db()
    print("✓ Tables created")

    print("\n[2/2] Seeding initial data...")
    await seed_initial_data()

    print("\n" + "=" * 50)
    print("Database initialization complete!")
    print("=" * 50)
    print(f"\nYou can now start the server with:")
    print(f"  python -m uvicorn app.main:app --host {settings.server.host} --port {settings.server.port}")


if __name__ == "__main__":
    asyncio.run(main())