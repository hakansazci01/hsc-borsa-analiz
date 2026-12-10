"""ORK-3 — Outbox pattern: DB yazımı + olay aynı transaction'da, yayın kaybolmaz.

Anayasa 2.3: DB yazımı + outbox satırı AYNI transaction'da. Ayrı worker outbox'u
okuyup WebSocket'e yayınlar. Yayın düşerse outbox'ta kalır. Canlı emir YOK.
"""
from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

MAX_ATTEMPTS = 5


class MemoryOutbox:
    def __init__(self) -> None:
        self._events: list[dict[str, Any]] = []

    def add(self, topic: str, payload: Any, *, commit: Any = None) -> dict[str, Any]:
        seq = len(self._events) + 1
        ev = {"seq": seq, "topic": str(topic), "payload": payload,
              "published": False, "attempts": 0,
              "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"), "live_allowed": False}
        self._events.append(ev)
        if callable(commit):
            commit()
        return ev

    def pending(self) -> list[dict[str, Any]]:
        return [e for e in self._events if not e["published"]]

    def after(self, seq: int) -> list[dict[str, Any]]:
        return [e for e in self._events if int(e["seq"]) > int(seq)]

    def mark_published(self, seq: int) -> bool:
        for e in self._events:
            if e["seq"] == seq:
                e["published"] = True
                return True
        return False

    def fail(self, seq: int) -> bool:
        for e in self._events:
            if e["seq"] == seq:
                e["attempts"] += 1
                return True
        return False


class PostgresOutbox:
    """TimescaleDB/PostgreSQL outbox — DB yazımı ile AYNI transaction'da."""

    TABLE = "hsc_outbox"

    async def ensure_table(self, conn: Any) -> None:
        await conn.execute(
            f"CREATE TABLE IF NOT EXISTS {self.TABLE} ("
            "seq BIGSERIAL PRIMARY KEY, topic TEXT NOT NULL, "
            "payload JSONB NOT NULL, published BOOLEAN NOT NULL DEFAULT FALSE, "
            "attempts INTEGER NOT NULL DEFAULT 0, "
            "at TIMESTAMPTZ NOT NULL DEFAULT now())")

    async def add_in_transaction(self, conn: Any, topic: str,
                                 payload: Any) -> dict[str, Any]:
        """CALLER `async with conn.transaction()` içinde çağırmalıdır."""
        row = await conn.fetchrow(
            f"INSERT INTO {self.TABLE}(topic, payload) VALUES($1, $2::jsonb) "
            "RETURNING seq", str(topic), json.dumps(payload, ensure_ascii=False))
        return {"ok": True, "seq": int(row["seq"]), "topic": str(topic),
                "live_allowed": False}

    async def pending(self, conn: Any) -> list[dict[str, Any]]:
        rows = await conn.fetch(
            f"SELECT seq, topic, payload FROM {self.TABLE} "
            "WHERE published = FALSE ORDER BY seq")
        return [{"seq": int(r["seq"]), "topic": r["topic"],
                 "payload": r["payload"]} for r in rows]

    async def mark_published(self, conn: Any, seq: int) -> bool:
        await conn.execute(
            f"UPDATE {self.TABLE} SET published = TRUE WHERE seq = $1", int(seq))
        return True

    async def fail(self, conn: Any, seq: int) -> bool:
        await conn.execute(
            f"UPDATE {self.TABLE} SET attempts = attempts + 1 WHERE seq = $1",
            int(seq))
        return True

    async def after(self, conn: Any, seq: int) -> list[dict[str, Any]]:
        rows = await conn.fetch(
            f"SELECT seq, topic, payload FROM {self.TABLE} "
            "WHERE seq > $1 ORDER BY seq", int(seq))
        return [{"seq": int(r["seq"]), "topic": r["topic"],
                 "payload": r["payload"]} for r in rows]


async def publish_pending(outbox: Any,
                          publish_fn: Callable[[dict[str, Any]], Awaitable[bool]],
                          *, max_batch: int = 100) -> dict[str, Any]:
    """Tek tur yayın. Başarısız olay outbox'ta kalır, sonraki turda tekrar denenir."""
    sent, failed = 0, 0
    for ev in outbox.pending()[:int(max_batch)]:
        if int(ev.get("attempts", 0)) >= MAX_ATTEMPTS:
            failed += 1
            continue
        try:
            ok = await publish_fn(ev)
        except Exception:
            ok = False
        if ok:
            outbox.mark_published(ev["seq"])
            sent += 1
        else:
            outbox.fail(ev["seq"])
            failed += 1
    return {"ok": True, "sent": sent, "failed": failed,
            "pending": len(outbox.pending()), "live_allowed": False}


async def catch_up(outbox: Any, last_seen_seq: int,
                   publish_fn: Callable[[dict[str, Any]], Awaitable[bool]]) -> dict[str, Any]:
    """Yeniden bağlanan cihaz için eksik olayları sırayla yayınlar."""
    missed = outbox.after(last_seen_seq)
    sent = 0
    for ev in missed:
        if await publish_fn(ev):
            sent += 1
        else:
            break  # sıra bozulmasın, kaldığı yerden devam
    return {"ok": True, "missed": len(missed), "sent": sent,
            "live_allowed": False}
