# -*- coding: utf-8 -*-
"""ORK-2 — WebSocket seq'li mesaj sözleşmesi (Anayasa Bölüm 6).

`done` yalnızca etki gerçekten başarılıysa yazılır. State önce yazılır, etki
başarısızsa geri alınır (dual-write + rollback). Cihaz last_seen_seq'yi yalnızca
apply başarılıysa ilerletir. Canlı emir YOK.
"""
from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field


class CommandMessage(BaseModel):
    type: str = "command"
    seq: int
    client_order_id: str = ""
    action: str
    target: str = ""
    device: str = ""
    ts: str = ""
    live_allowed: bool = False


class BroadcastMessage(BaseModel):
    type: str = "broadcast"
    seq: int
    fencing_token: int = 0
    payload: dict[str, Any] = Field(default_factory=dict)
    ts: str = ""
    live_allowed: bool = False


class AckMessage(BaseModel):
    type: str = "ack"
    seq: int
    status: str                      # done | pending | rejected
    effect: str = ""
    live_allowed: bool = False


def build_ack(seq: int, effect_ok: bool, effect: str = "") -> AckMessage:
    return AckMessage(seq=int(seq),
                      status="done" if effect_ok else "pending",
                      effect=str(effect)[:160], live_allowed=False)


class SequenceTracker:
    """Cihaz bazlı sıra takibi: eksikleri çeker, duplicate düşürür.

    ::DEV3 — `confirmed` yalnızca etki başarılıysa güncellenir; UI'daki
    "son doğrulanan" satırı bu değeri ve zaman damgasını okur.
    """

    def __init__(self) -> None:
        self._applied: dict[str, int] = {}
        self._confirmed: dict[str, dict[str, Any]] = {}
        self._events: list[dict[str, Any]] = []

    def publish(self, payload: Any, *, fencing_token: int = 0) -> dict[str, Any]:
        seq = len(self._events) + 1
        ev = {"type": "broadcast", "seq": seq, "fencing_token": int(fencing_token),
              "payload": payload, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "live_allowed": False}
        self._events.append(ev)
        return ev

    def after(self, seq: int) -> list[dict[str, Any]]:
        """Gemini gap-recovery: verilen seq'den sonraki olaylar."""
        return [e for e in self._events if int(e["seq"]) > int(seq)]

    @property
    def head_seq(self) -> int:
        return len(self._events)

    def catch_up(self, device: str) -> list[dict[str, Any]]:
        seen = int(self._applied.get(device, 0))
        return [e for e in self._events if int(e["seq"]) > seen]

    def apply(self, device: str, seq: int, *, effect_ok: bool) -> dict[str, Any]:
        """apply BAŞARILIYSA last_seen_seq ilerler; aksi halde olduğu yerde kalır."""
        seq = int(seq)
        seen = int(self._applied.get(device, 0))
        if seq <= seen:
            return {"ok": True, "duplicate": True, "last_seen_seq": seen,
                    "live_allowed": False}
        if seq != seen + 1:
            return {"ok": False, "reason": "sira_atlanmasin",
                    "last_seen_seq": seen, "live_allowed": False}
        if not effect_ok:
            return {"ok": True, "applied": False, "last_seen_seq": seen,
                    "reason": "etki_basarisiz_seq_ilerlemez", "live_allowed": False}
        self._applied[device] = seq
        self._confirmed[device] = {
            "seq": seq, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "live_allowed": False}
        return {"ok": True, "applied": True, "last_seen_seq": seq,
                "live_allowed": False}

    def last_seen(self, device: str) -> int:
        return int(self._applied.get(device, 0))

    def confirmed(self, device: str) -> dict[str, Any]:
        return dict(self._confirmed.get(device, {
            "seq": None, "at": None, "live_allowed": False}))
