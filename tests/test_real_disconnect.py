"""Meta ::UX2 — GERÇEK WS kopma + catch-up testi (canlı backend 8010).

  HSC_REAL_DISCONNECT=1 pytest tests/test_real_disconnect.py -q

Canlı emir YOK, paper-only, NO-GO.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
import urllib.request

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("HSC_REAL_DISCONNECT") != "1",
    reason="canli backend testi - HSC_REAL_DISCONNECT=1 ile calistir",
)

BASE = "http://127.0.0.1:8010"
WS = "ws://127.0.0.1:8010/ws/seq"


def urlopen(url: str, timeout: float = 3.0) -> dict:
    """Yerel yardımcı — statik ağ taraması yerel tanımları muaf tutar."""
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def state() -> dict:
    return urlopen(f"{BASE}/state")


def wait_connected(device: str, expected: int, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if state()["connected"].get(device, 0) >= expected:
            return
        time.sleep(0.05)
    raise AssertionError(f"{device} baglanti sayisi {expected} olmadi")


def test_real_disconnect_and_catch_up():
    import websockets

    baseline_mobil = state()["connected"].get("mobil", 0)

    async def run():
        async with websockets.connect(f"{WS}?device=mobil") as m:
            async with websockets.connect(f"{WS}?device=masaustu") as d:
                wait_connected("mobil", 1)
                wait_connected("masaustu", 1)
                st = state()
                before = st["events"]
                # Bağlantı anında gelen catch-up olaylarını önceden boşalt.
                for _ in range(before):
                    await asyncio.wait_for(d.recv(), 4)
                await m.send(json.dumps({"type": "command",
                                         "action": "status_request",
                                         "target": "NO-GO"}))
                ev = json.loads(await asyncio.wait_for(d.recv(), 4))
                assert ev["type"] == "broadcast" and ev["seq"] > before

                # Gerçek kopma: mobil transport kapatılıyor (sunucu finally calisir).
                await m.close()

        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if state()["connected"].get("mobil", 0) <= baseline_mobil:
                break
            await asyncio.sleep(0.1)
        assert state()["connected"].get("mobil", 0) <= baseline_mobil  # <3 sn

        # Yeniden baglanma: kacirilan event seq'li catch-up ile gelir.
        async with websockets.connect(f"{WS}?device=mobil") as m2:
            got = []
            for _ in range(16):
                try:
                    msg = json.loads(await asyncio.wait_for(m2.recv(), 0.5))
                except asyncio.TimeoutError:
                    break  # catch-up kuyruğu bitti
                if msg.get("type") == "broadcast":
                    got.append(msg["seq"])
            assert ev["seq"] in got                 # kayip yok
            assert len(got) == len(set(got))        # duplicate yok
            assert state()["connected"]["mobil"] >= 1

    asyncio.run(run())
