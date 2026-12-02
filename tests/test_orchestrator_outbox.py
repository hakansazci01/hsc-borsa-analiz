"""ORK-3 — Outbox: yayın düşerse kayıp yok, catch-up sıralı. Canlı emir YOK."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from backend.app.workers.outbox import (MemoryOutbox, PostgresOutbox,
                                        catch_up, publish_pending)


def test_outbox_no_loss_on_failure():
    async def run():
        box = MemoryOutbox()
        committed = []
        for i in range(3):
            box.add("broadcast", {"i": i}, commit=lambda i=i: committed.append(i))
        assert committed == [0, 1, 2]

        calls = []

        async def flaky(ev):
            calls.append(ev["seq"])
            return ev["seq"] != 2  # 2. yayın düşsün

        r1 = await publish_pending(box, flaky)
        assert r1["sent"] == 2 and r1["failed"] == 1
        assert [e["seq"] for e in box.pending()] == [2]
        assert box._events[1]["attempts"] == 1

        async def ok(_ev):
            return True

        r2 = await publish_pending(box, ok)
        assert r2["sent"] == 1 and r2["pending"] == 0
        assert calls == [1, 2, 3]  # ilk tur; düşen olay 2. turda `ok` ile yayınlandı

    asyncio.run(run())


def test_catch_up_in_order():
    async def run():
        box = MemoryOutbox()
        for i in range(5):
            box.add("broadcast", {"i": i})
        seen = []

        async def collect(ev):
            seen.append(ev["seq"])
            return True

        r = await catch_up(box, 2, collect)
        assert r["missed"] == 3 and r["sent"] == 3
        assert seen == [3, 4, 5]

    asyncio.run(run())


def test_postgres_outbox_same_transaction_simulation():
    """Domain yazımı + outbox AYNI transaction'da (Meta ::DEV1)."""
    class FakeConn:
        def __init__(self):
            self.calls = []
            self.tx_count = 0

        @asynccontextmanager
        async def transaction(self):
            self.tx_count += 1
            yield

        async def execute(self, sql, *args):
            self.calls.append(("execute", sql))

        async def fetchrow(self, sql, *args):
            self.calls.append(("fetchrow", sql))
            return {"seq": 42}

    async def run():
        conn = FakeConn()
        box = PostgresOutbox()
        outbox_sql = None
        async with conn.transaction():
            await conn.execute("INSERT INTO hsc_integration_audit(payload) VALUES($1)")
            r = await box.add_in_transaction(conn, "broadcast", {"x": 1})
            outbox_sql = conn.calls[-1][1]
        assert r["seq"] == 42 and conn.tx_count == 1
        assert "INSERT INTO hsc_outbox" in outbox_sql
        assert len([c for c in conn.calls if "INSERT" in c[1]]) == 2

    asyncio.run(run())


def test_max_attempts_fail_closed():
    async def run():
        box = MemoryOutbox()
        box.add("broadcast", {"x": 1})

        async def always_fail(_ev):
            return False

        for _ in range(5):
            await publish_pending(box, always_fail)
        assert len(box.pending()) == 1
        assert box._events[0]["attempts"] == 5

    asyncio.run(run())
