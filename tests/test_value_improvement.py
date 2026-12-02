"""Değer iyileştirme testleri — canlı YOK."""

from __future__ import annotations

from ui import value_improvement as vi


def test_candidates_projection():
    c = vi.candidates()
    assert c["ok"] is True and len(c["rows"]) >= 3
    assert c["saving_tl"] > 0 and c["potential_savings"] > 0
    p = vi.projection()
    assert p["ok"] is True and p["projected_ratio"] is not None
    assert p["projected_ratio"] > p["current_ratio"]


def test_audit_never_go():
    a = vi.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
