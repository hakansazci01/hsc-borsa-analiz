"""Meta yeni görevleri — araştırma doğrulama testleri (canlı YOK)."""

from __future__ import annotations

from ui import research_validation as r


def test_g1_pbo():
    assert r.pbo_report(0.333)["verdict"] == "NO-GO"
    assert r.pbo_report(0.05)["verdict"] == "GO-ADAYI"
    assert r.pbo_report(None)["ok"] is False


def test_g2_hansen_hodrick():
    out = r.overlapping_return_correction(5, 500)
    assert out["effective_n"] == 100 and out["t_correction"] == 2.2361
    assert r.overlapping_return_correction(0, 100)["ok"] is False


def test_g3_rolling_panel():
    out = r.rolling_ic_panel([0.05] * 60, 20)
    assert out["ok"] is True and "panel" in out


def test_g4_multiple_testing():
    out = r.multiple_testing_report({"a": 0.8, "b": 0.9, "c": 0.7})
    assert out["any_significant"] is False and out["verdict"] == "NO-GO"


def test_g5_research_summary():
    hac = {"significant": False}
    pbo = {"verdict": "NO-GO"}
    holm = {"any_significant": False}
    out = r.research_summary(hac, pbo, holm)
    assert out["verdict"] == "NO-GO" and out["live_allowed"] is False
