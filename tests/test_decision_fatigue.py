"""Karar yorgunluğu testleri — canlı YOK."""

from __future__ import annotations

from ui import decision_fatigue as df


def test_load_and_recommend():
    heavy = df.load_score(50)
    light = df.load_score(50, simple_view=True)
    assert heavy["ok"] is True and heavy["level"] == "yüksek"
    assert light["level"] == "düşük" and light["visible"] == 5
    assert df.recommend(50)["use_simple"] is True
    assert df.recommend(50, simple_view=True)["use_simple"] is False
    assert df.load_score(-1)["ok"] is False


def test_audit_never_go():
    a = df.audit(50)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["use_simple"] is True and a["live_allowed"] is False
    assert df.audit(5)["use_simple"] is False
