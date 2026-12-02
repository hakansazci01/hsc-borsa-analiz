"""Meta ::DEV5 — catch-up buffer soak testi. Kayıp/duplicate yok, bütçe içinde."""
from __future__ import annotations

import time

from backend.app.core.protocol import SequenceTracker

EVENTS = 5000


def test_catch_up_soak_no_loss_no_duplicate():
    t = SequenceTracker()
    t0 = time.perf_counter()
    for i in range(EVENTS):
        t.publish({"i": i})
    took = time.perf_counter() - t0

    got = t.catch_up("mobil")
    assert len(got) == EVENTS
    assert [e["seq"] for e in got] == list(range(1, EVENTS + 1))
    assert len({e["seq"] for e in got}) == EVENTS
    for e in got:
        assert t.apply("mobil", e["seq"], effect_ok=True)["applied"] is True
    assert t.catch_up("mobil") == []  # apply sonrası boş (idempotent)
    assert took < 5.0, f"catch-up buffer yavas: {took:.2f} sn"
    assert t.head_seq == EVENTS
