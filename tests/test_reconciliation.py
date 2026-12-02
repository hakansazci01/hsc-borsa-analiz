"""Mutabakat testleri — canlı YOK, salt okunur."""

from __future__ import annotations

from ui import reconciliation as rec


def test_clean_empty():
    r = rec.audit(decisions=[], paper=[], observations=[])
    assert r["clean"] is True and r["verdict"] == "NO-GO"
    assert r["live_allowed"] is False


def test_orphan_trade_detected():
    d = [{"id": "a", "ts": 1}]
    p = [{"id": "b", "ts": 2}]
    o = [{"id": "obs", "ts": 1}]
    r = rec.audit(decisions=d, paper=p, observations=o)
    assert r["clean"] is False and r["orphan_trades"] == 1
    assert any("paper_islemi_kararsiz" in x for x in r["problems"])


def test_duplicate_and_order():
    d = [{"id": "a", "ts": 2}, {"id": "a", "ts": 1}]
    r = rec.audit(decisions=d, paper=[], observations=[])
    assert r["clean"] is False
    assert any("duplicate_id" in x for x in r["problems"])
    r2 = rec.startup_check(decisions=[{"id": "a", "ts": 1}, {"id": "b", "ts": 2}],
                           paper=[], observations=[])
    assert r2["clean"] is True
