# -*- coding: utf-8 -*-
"""::DEV229 — kağıt maker/spread simülasyonu; emir YOK."""
from __future__ import annotations

from ui import maker_spread as ms, order_gate


def _book(spread_pct: float = 0.5) -> dict[str, float]:
    mid = 59000.0
    half = mid * spread_pct / 100.0 / 2.0
    bid, ask = mid - half, mid + half
    return {"bid": bid, "ask": ask, "mid": mid, "spread_pct": spread_pct}


def test_book_reads_fake_feed(monkeypatch):
    feed = {"bidPrice": "100", "askPrice": "100.5"}
    b = ms.book(lambda: feed)
    assert b["mid"] == 100.25 and b["spread_pct"] > 0
    assert ms.book(lambda: (_ for _ in ()).throw(RuntimeError())) == {}


def test_spread_floor_blocks_thin_book(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    thin = ms.plan(_book(0.1))
    assert thin["ran"] is False and "maliyet" in thin["reason"]
    wide = ms.plan(_book(0.5))
    assert wide["ran"] is True and wide["order_sent"] is False
    assert wide["verdict"] == "NO-GO" and wide["live_allowed"] is False


def test_inventory_skew_and_reservation(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": True, "live_allowed": False, "verdict": "NO-GO"})
    long_ = ms.plan(_book(), inventory_pct=70)
    short = ms.plan(_book(), inventory_pct=30)
    assert long_["sell_factor"] > long_["buy_factor"]
    assert short["buy_factor"] > short["sell_factor"]
    assert long_["reservation"] < short["reservation"]


def test_markout_and_gate(monkeypatch):
    assert ms.markout({"mid": 100}, {"mid": 100.1}) > 0
    monkeypatch.setattr(order_gate, "status", lambda: {
        "paper_only": False, "live_allowed": True})
    assert ms.plan(_book())["ran"] is False


def test_ledger_chain_and_summary(monkeypatch, tmp_path):
    monkeypatch.setattr(ms, "LEDGER", tmp_path / "ledger.jsonl")
    ms.record({"spread_pct": 0.4, "markout_bps": 1.2})
    ms.record({"spread_pct": 0.6, "markout_bps": -0.5})
    s = ms.summary()
    assert s["records"] == 2 and s["order_sent"] == 0
    assert s["verdict"] == "NO-GO" and s["live_allowed"] is False
