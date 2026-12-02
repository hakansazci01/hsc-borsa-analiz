"""Paralel verify testleri — canlı YOK."""

from __future__ import annotations

from ui import parallel_verify as pv


def test_estimate():
    one = pv.estimate(18.0, 1)
    four = pv.estimate(18.0, 4)
    assert one["ok"] is True and four["ok"] is True
    assert four["speedup"] > one["speedup"]
    assert four["projected_min"] < one["projected_min"]
    assert pv.estimate(18.0, 0)["ok"] is False


def test_recommend_and_audit():
    r = pv.recommend(18.0)
    assert r["ok"] is True and r["workers"] is not None
    a = pv.audit(18.0)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["projected_min"] is not None and a["live_allowed"] is False
