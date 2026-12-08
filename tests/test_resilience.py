"""Meta ::DEV20 — self-healing hata kurtarma testleri. Emir YOK, NO-GO."""
from __future__ import annotations

import pytest

from backend.app.core.resilience import MAX_ATTEMPTS, RetryPolicy, retry, state_for


class FakeRng:
    def randint(self, _lo, hi):
        return hi  # en kötü jitter (üst sınır)


@pytest.mark.asyncio
async def test_retry_recovers_with_backoff():
    slept = []

    async def sleep(sec):
        slept.append(sec)

    policy = RetryPolicy(sleeper=sleep, rng=FakeRng())
    calls = {"n": 0}

    async def flaky():
        calls["n"] += 1
        return {"ok": calls["n"] >= 3}

    r = await retry(flaky, policy)
    assert r["ok"] is True and r["state"] == "BAGLI" and r["attempts"] == 3
    assert calls["n"] == 3 and len(slept) == 2
    assert slept[1] >= slept[0] * 1.5  # exponential + jitter (en kötü durum)
    assert r["live_allowed"] is False


@pytest.mark.asyncio
async def test_retry_gives_up_and_koptu():
    async def sleep(_sec):
        return None

    policy = RetryPolicy(sleeper=sleep, rng=FakeRng(), max_attempts=4)

    async def down():
        raise RuntimeError("backend yok")

    r = await retry(down, policy)
    assert r["ok"] is False and r["state"] == "KOPTU"
    assert r["attempts"] == 4 and len(r["history"]) == 4
    assert r["result"]["reason"] == "yeniden_deneme_tukendi"
    assert r["live_allowed"] is False


def test_resilient_health_endpoint():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.get("/health/resilient")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["state"] == "BAGLI" and r.json()["attempts"] == 1
    assert r.json()["live_allowed"] is False


def test_state_transitions_and_cap():
    assert state_for(0, ok=True) == "BAGLI"
    assert state_for(1, ok=False) == "YENIDEN_DENENIYOR"
    assert state_for(MAX_ATTEMPTS, ok=False) == "KOPTU"
    assert state_for(1, ok=False, closed=True) == "KAPALI"
    p = RetryPolicy(rng=FakeRng())
    assert p.delay_ms(8) <= 30000
    assert p.delay_ms(20) == 30000  # jitter SONRASI üst sınır (cap)
