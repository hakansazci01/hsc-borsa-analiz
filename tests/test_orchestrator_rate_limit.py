"""ORK-5 — weight bütçesi ve emir rate limit testleri. Canlı emir YOK."""
from __future__ import annotations

from backend.app.core.rate_limit import OrderRateBucket, WeightBudget


def test_weight_thresholds():
    b = WeightBudget(limit=100, slow_at=0.8, stop_at=0.9)
    assert b.observe_header(10)["action"] == "devam"
    assert b.observe_header(80)["action"] == "yavaslat"
    assert b.observe_header(95)["action"] == "dur"
    assert b.observe_header("bos")["ok"] is False
    assert b.status()["live_allowed"] is False


def test_order_bucket_window():
    b = OrderRateBucket(limit=3, window_sec=10)
    assert [b.allow(now=100)["allowed"] for _ in range(4)] == [True, True, True, False]
    assert b.allow(now=111)["allowed"] is True  # eski pencere dustu
    assert b.allow(now=111)["live_allowed"] is False
