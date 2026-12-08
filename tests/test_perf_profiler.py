"""Performans profili testleri — canlı YOK."""

from __future__ import annotations

from ui import perf_profiler as pp


def test_measure():
    r = pp.measure(lambda: sum(range(100)), repeats=2)
    assert r["ok"] is True and r["mean_ms"] >= 0
    assert r["repeats"] == 2
    assert pp.measure(None)["ok"] is False


def test_cache_probe_and_report(monkeypatch):
    # AĞ YOK: tr_candles.fetch gerçek borsapy çağrısını taklit et; TTL cache
    # mekanizması bu taklit üzerinden deterministik ölçülsün.
    import borsapy

    from tests import offline_fakes as fakes

    class _FakeCrypto:
        def __init__(self, symbol: str) -> None:
            self.symbol = symbol

        def history(self, period: str, interval: str):
            return fakes.fake_ohlcv(self.symbol, interval, 120)

    monkeypatch.setattr(borsapy, "Crypto", _FakeCrypto)
    p = pp.cache_probe("BTC_TRY", "4h", 120)
    assert p["ok"] is True
    assert p["hits"] >= 1 and p["misses"] >= 1
    r = pp.report()
    assert r["ok"] is True and "PERFORMANS" in r["text"]
    a = pp.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
