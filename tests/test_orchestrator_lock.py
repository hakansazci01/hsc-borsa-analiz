"""ORK-1 — sunucu kilidi + idempotency: unit, mock Redis, çift cihaz simülasyonu.

Canlı emir YOK, ağ YOK. Anayasa v1.0 Bölüm 4.2 / 4.3.
"""
from __future__ import annotations

import asyncio

from backend.app.core.idempotency import (MemoryIdempotencyStore,
                                          RedisIdempotencyStore,
                                          client_order_id)
from backend.app.core.lock import (DistributedLock, MemoryLockBackend,
                                   RedisLockBackend)


def test_client_order_id_deterministic():
    args = ("u1", "BTC_TRY", "AL", 0.01, 50000, "v1", 1795580000 // 60)
    a = client_order_id(*args)
    assert a == client_order_id(*args) and a.startswith("HSC-")
    assert a != client_order_id("u2", *args[1:])


def test_lock_acquire_release_and_fencing():
    async def run():
        backend = MemoryLockBackend()
        lock = DistributedLock(backend, ttl_sec=5)
        a = await lock.acquire("BTC_TRY", token="token-a")
        b = await lock.acquire("BTC_TRY", token="token-b")
        assert a["ok"] is True and a["fencing_token"] == 1
        assert b["ok"] is False and "baska_cihaz" in b["reason"]
        wrong = await lock.release("BTC_TRY", "token-b")
        assert wrong["ok"] is False
        ok = await lock.release("BTC_TRY", "token-a")
        assert ok["ok"] is True
        again = await lock.acquire("BTC_TRY", token="token-c")
        assert again["ok"] is True and again["fencing_token"] == 2

    asyncio.run(run())


def test_lock_expiry():
    async def run():
        lock = DistributedLock(MemoryLockBackend(), ttl_sec=0.01)
        assert (await lock.acquire("ETH_TRY", token="t1"))["ok"] is True
        await asyncio.sleep(0.03)
        assert (await lock.acquire("ETH_TRY", token="t2"))["ok"] is True

    asyncio.run(run())


def test_idempotency_duplicate_rejected():
    async def run():
        store = MemoryIdempotencyStore()
        oid = client_order_id("u", "BTC_TRY", "AL", 1, 2, "v1", 1)
        r1 = await store.register(oid, {"status": "accepted"})
        r2 = await store.register(oid, {"status": "accepted"})
        assert r1["accepted"] is True and r2["duplicate"] is True
        assert r2["result"]["result"] == {"status": "accepted"}
        assert (await store.register(""))["ok"] is False

    asyncio.run(run())


def test_redis_backends_with_mock_client():
    class FakeRedis:
        def __init__(self):
            self.values = {}

        async def set(self, key, value, **kw):
            if kw.get("nx") and key in self.values:
                return False
            self.values[key] = value
            return True

        async def get(self, key):
            return self.values.get(key)

        async def eval(self, script, n, key, token):
            if self.values.get(key) == token:
                del self.values[key]
                return 1
            return 0

    async def run():
        client = FakeRedis()
        lock = DistributedLock(RedisLockBackend(client), ttl_sec=5)
        r1 = await lock.acquire("BTC_TRY", token="a")
        r2 = await lock.acquire("BTC_TRY", token="b")
        assert r1["ok"] is True and r2["ok"] is False
        assert (await lock.release("BTC_TRY", "a"))["ok"] is True

        store = RedisIdempotencyStore(client)
        x = await store.register("id-1", "sonuc")
        y = await store.register("id-1", "baska")
        assert x["accepted"] is True and y["duplicate"] is True

    asyncio.run(run())


def test_concurrent_stress_one_winner():
    """Meta ::DEV2 — 50 eşzamanlı istekten tam biri kazanır."""
    async def run():
        lock = DistributedLock(MemoryLockBackend(), ttl_sec=0.03)

        async def burst():
            return await asyncio.gather(*[
                lock.acquire("BTC_TRY", token=f"t{i}") for i in range(50)])

        first = await burst()
        winners = [r for r in first if r["ok"]]
        assert len(winners) == 1
        await asyncio.sleep(0.05)  # TTL dolması
        second = await burst()
        winners2 = [r for r in second if r["ok"]]
        assert len(winners2) == 1
        assert winners2[0]["fencing_token"] > winners[0]["fencing_token"]

    asyncio.run(run())


def test_two_devices_cannot_double_order_simulation():
    """İki cihaz aynı anda deniyor — tam biri kazanır, duplicate emir yok."""
    async def run():
        lock = DistributedLock(MemoryLockBackend(), ttl_sec=5)
        results = await asyncio.gather(
            lock.acquire("BTC_TRY", token="mobil"),
            lock.acquire("BTC_TRY", token="masaustu"),
        )
        winners = [r for r in results if r["ok"]]
        assert len(winners) == 1
        store = MemoryIdempotencyStore()
        oid = client_order_id("u", "BTC_TRY", "AL", 1, 2, "v1", 1)
        rs = await asyncio.gather(store.register(oid), store.register(oid))
        assert sum(1 for r in rs if r["accepted"]) == 1

    asyncio.run(run())
