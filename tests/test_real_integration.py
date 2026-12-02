"""Gerçek Redis + TimescaleDB entegrasyonu (Google AI Mode önerisi).

Varsayılan test suite'inde atlanır; çalıştırmak için:
  HSC_REAL_INTEGRATION=1 pytest tests/test_real_integration.py -q
Canlı emir YOK, paper-only.
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("HSC_REAL_INTEGRATION") != "1",
    reason="gerçek servis testi - HSC_REAL_INTEGRATION=1 ile calistir",
)

# Başka bir Docker projesi host 5432/6379'u kullandığı için 5433/6380'e eşlendi.
REDIS_URL = "redis://127.0.0.1:6380/0"
PG_DSN = "postgresql://hsc:hsc_local_only@127.0.0.1:5433/hsc"


def test_real_redis_lock_and_fencing():
    import redis.asyncio as r

    from backend.app.core.lock import DistributedLock, RedisLockBackend

    async def run():
        client = r.from_url(REDIS_URL, socket_connect_timeout=3,
                            socket_timeout=3)
        try:
            lock = DistributedLock(RedisLockBackend(client), ttl_sec=2)
            key = "BTC_TRY"
            a = await lock.acquire(key, token=uuid.uuid4().hex)
            b = await lock.acquire(key, token=uuid.uuid4().hex)
            assert a["ok"] is True and a["fencing_token"] >= 1
            assert b["ok"] is False and "baska_cihaz" in b["reason"]
            wrong = await lock.release(key, "yanlis-token")
            assert wrong["ok"] is False  # başkasının kilidini silme YASAK
            ok = await lock.release(key, a["token"])
            assert ok["ok"] is True
            again = await lock.acquire(key, token=uuid.uuid4().hex)
            assert again["ok"] is True
            assert again["fencing_token"] > a["fencing_token"]
            await lock.release(key, again["token"])
        finally:
            await client.aclose()

    asyncio.run(run())


def test_real_timescale_atomic_transaction():
    import asyncpg

    async def run():
        conn = await asyncpg.connect(PG_DSN, timeout=3)
        try:
            await conn.execute(
                "CREATE TABLE IF NOT EXISTS hsc_integration_audit "
                "(seq SERIAL PRIMARY KEY, payload JSONB NOT NULL)")
            before = await conn.fetchval("SELECT count(*) FROM hsc_integration_audit")
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO hsc_integration_audit(payload) VALUES($1::jsonb)",
                    '{"event":"outbox_atomic_check"}',
                )
                await conn.execute(
                    "INSERT INTO hsc_integration_audit(payload) VALUES($1::jsonb)",
                    '{"event":"second_row"}',
                )
            after = await conn.fetchval("SELECT count(*) FROM hsc_integration_audit")
            assert after - before == 2

            # rollback: ikinci işlem görünmez olmalı
            try:
                async with conn.transaction():
                    await conn.execute(
                        "INSERT INTO hsc_integration_audit(payload) VALUES($1::jsonb)",
                        '{"event":"rolled_back"}',
                    )
                    raise RuntimeError("rollback tetikle")
            except RuntimeError:
                pass
            final = await conn.fetchval("SELECT count(*) FROM hsc_integration_audit")
            assert final == after
        finally:
            await conn.close()

    asyncio.run(run())


def test_real_redis_concurrency_and_idempotency_stress():
    """Meta ::DEV2 — gerçek Redis'te 50 eşzamanlı kilit + idempotency yarışı."""
    import redis.asyncio as r

    from backend.app.core.idempotency import RedisIdempotencyStore
    from backend.app.core.lock import DistributedLock, RedisLockBackend

    async def run():
        client = r.from_url(REDIS_URL, socket_connect_timeout=3,
                            socket_timeout=3)
        try:
            lock = DistributedLock(RedisLockBackend(client), ttl_sec=2)
            key = "BTC_TRY"

            async def burst(round_no: int):
                return await asyncio.gather(*[
                    lock.acquire(key, token=f"r{round_no}-{i}")
                    for i in range(50)])

            first = await burst(1)
            winners = [x for x in first if x["ok"]]
            assert len(winners) == 1
            assert await lock.release(key, winners[0]["token"])  # ok True

            second = await burst(2)
            winners2 = [x for x in second if x["ok"]]
            assert len(winners2) == 1
            assert winners2[0]["fencing_token"] > winners[0]["fencing_token"]
            await lock.release(key, winners2[0]["token"])

            store = RedisIdempotencyStore(client)
            oid = "stress-client-order-" + uuid.uuid4().hex[:12]
            regs = await asyncio.gather(*[
                store.register(oid, {"n": i}) for i in range(50)])
            assert sum(1 for x in regs if x["accepted"]) == 1
            assert sum(1 for x in regs if x["duplicate"]) == 49
        finally:
            await client.aclose()

    asyncio.run(run())


def test_real_outbox_atomic_with_domain_write():
    """Meta ::DEV1 — domain yazımı + outbox AYNI DB transaction'da."""
    import asyncpg

    from backend.app.workers.outbox import PostgresOutbox

    async def run():
        conn = await asyncpg.connect(PG_DSN, timeout=3)
        box = PostgresOutbox()
        try:
            await box.ensure_table(conn)
            import uuid

            marker = "dev1_atomic_" + uuid.uuid4().hex[:12]
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO hsc_integration_audit(payload) VALUES($1::jsonb)",
                    json.dumps({"marker": marker}),
                )
                r = await box.add_in_transaction(
                    conn, "broadcast", {"marker": marker, "event": "committed"})
            n1 = await conn.fetchval(
                "SELECT count(*) FROM hsc_integration_audit "
                "WHERE payload->>'marker' = $1", marker)
            n2 = await conn.fetchval(
                "SELECT count(*) FROM hsc_outbox WHERE payload->>'marker' = $1",
                marker)
            assert n1 == 1 and n2 == 1 and r["seq"] > 0

            try:
                async with conn.transaction():
                    await conn.execute(
                        "INSERT INTO hsc_integration_audit(payload) VALUES($1::jsonb)",
                        json.dumps({"marker": marker + "_rb"}),
                    )
                    await box.add_in_transaction(
                        conn, "broadcast", {"marker": marker + "_rb"})
                    raise RuntimeError("rollback")
            except RuntimeError:
                pass
            rb1 = await conn.fetchval(
                "SELECT count(*) FROM hsc_integration_audit "
                "WHERE payload->>'marker' = $1", marker + "_rb")
            rb2 = await conn.fetchval(
                "SELECT count(*) FROM hsc_outbox WHERE payload->>'marker' = $1",
                marker + "_rb")
            assert rb1 == 0 and rb2 == 0
        finally:
            await conn.close()

    asyncio.run(run())
