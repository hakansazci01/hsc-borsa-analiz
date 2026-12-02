# -*- coding: utf-8 -*-
"""::DEV184 — gerçek veri, kağıt emir; gerçek para asla açılmaz."""
from __future__ import annotations

import pytest

from ui import gercek_veri_paper_test as g


def test_safety_is_fail_closed():
    s = g.safety()
    assert s["safe"] is True and s["verdict"] == "NO-GO"
    assert s["live_allowed"] is False


def test_simulate_deducts_cost_per_trade():
    prices = [100, 99.5, 99.0, 99.8, 100.6, 100.0, 100.5, 101.2]
    r = g.simulate(prices, cost_pct=0.6, threshold_pct=0.4)
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    assert r["cost_pct_per_trade"] == 0.6
    for t in r["detail"]:
        assert t["net_pct"] == pytest.approx(t["gross_pct"] - 0.6)
    assert r["net_pct_total"] == pytest.approx(
        sum(t["net_pct"] for t in r["detail"]))


def test_threshold_never_below_cost():
    """::DEV188 — %0,25 eşik + %0,6 maliyet her işlemi zarara sokardı."""
    prices = [100, 99.0, 100.8, 99.0, 100.9]
    r = g.simulate(prices, cost_pct=0.6, threshold_pct=0.25)
    assert r["effective_threshold_pct"] == 0.6
    assert r["ran"] is True and r["verdict"] == "NO-GO"
    if r["detail"]:
        assert all(t["net_pct"] > 0 for t in r["detail"])


def test_simulate_refuses_when_real_orders_allowed(monkeypatch):
    monkeypatch.setattr(g.order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True})
    r = g.simulate([100, 99, 101])
    assert r["ran"] is False and r["go"] is False
    assert r["live_allowed"] is False


def test_run_live_writes_evidence_without_orders(tmp_path, monkeypatch):
    from ui import auth

    monkeypatch.setattr(g.time, "sleep", lambda _s: None)
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(g, "__file__", str(tmp_path / "mod.py"))
    values = iter([[100.0], [99.6], [100.4], [99.5], [100.3]])
    r = g.run_live(duration_sec=10, interval_sec=0, max_cycles=5,
                   symbols=["BTC_TRY"], price_source=lambda _u: next(values))
    assert r["ran"] is True and r["cycles"] == 5
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert (tmp_path / "gercek_veri_paper_test.jsonl").exists()
    assert "NO-GO" in open(r["report"], encoding="utf-8").read()


def test_default_source_uses_real_readonly_ticker(monkeypatch, tmp_path):
    from ui import auth, binance_tr_bot as bt

    monkeypatch.setattr(g.time, "sleep", lambda _s: None)
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(g, "__file__", str(tmp_path / "mod.py"))
    values = iter([100.0, 99.5, 100.2, 99.6, 100.4])
    monkeypatch.setattr(bt, "ticker_price", lambda _s: next(values))
    r = g.run_live(duration_sec=10, interval_sec=0, max_cycles=5)
    assert r["ran"] is True and r["samples"] == 5
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_two_symbols_are_never_mixed(tmp_path, monkeypatch):
    """::DEV191 — BTC/ETH fiyatları aynı seriye girerse %69000 sahte kâr olur."""
    from ui import auth

    monkeypatch.setattr(g.time, "sleep", lambda _s: None)
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(g, "__file__", str(tmp_path / "mod.py"))
    seq = iter(range(5))

    def source(_u):
        i = next(seq)
        return {"BTC_TRY": 100000.0 + i * 100, "ETH_TRY": 3000.0 + i * 3}

    r = g.run_live(duration_sec=10, interval_sec=0, max_cycles=5,
                   symbols=["BTC_TRY", "ETH_TRY"], price_source=source)
    assert set(r["per_symbol"]) == {"BTC_TRY", "ETH_TRY"}
    assert r["samples"] == 10
    assert all(abs(t["gross_pct"]) <= 25 for t in r["detail"])
    assert abs(r["net_pct_total"]) < 1000
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_no_trade_is_explained_with_market_stats(tmp_path, monkeypatch):
    """::DEV192 — işlem yoksa 'fırsat yok' mu, 'kural bozuk' mu ayrımı yazılır."""
    from ui import auth

    monkeypatch.setattr(g.time, "sleep", lambda _s: None)
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(g, "__file__", str(tmp_path / "mod.py"))
    vals = iter([100.0, 100.05, 100.02, 100.08, 100.04])
    r = g.run_live(duration_sec=10, interval_sec=0, max_cycles=5,
                   price_source=lambda _u: next(vals))
    assert r["trades"] == 0
    assert r["market_stats"]["BTC_TRY"]["opportunities"] == 0
    text = open(r["report"], encoding="utf-8").read()
    assert "fırsat" in text and "zarar değil" in text


def test_protocol_is_read_only_and_no_go():
    p = g.protocol()
    assert p["sure"] == "1 saat"
    assert p["guvenlik"]["safe"] is True
    assert p["live_allowed"] is False and p["verdict"] == "NO-GO"
    assert any("gerçek emir çıkmaz" in a for a in p["adimlar"])
