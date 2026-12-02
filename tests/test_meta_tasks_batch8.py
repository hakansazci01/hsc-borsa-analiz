"""Meta 8. parti — dayanıklılık testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch8 as m


def test_g1_health_check():
    h = m.health_check(4, True, True, False)
    assert h["healthy"] is True and h["reasons"] == []
    bad = m.health_check(2, True, True, True)
    assert bad["healthy"] is False
    assert "surec_eksik" in bad["reasons"] and "edge_go_True" in bad["reasons"]
    assert m.health_check("x", True, True, False)["ok"] is False


def test_g2_backup_restore():
    assert m.backup_restore([1, 2, 3], [1, 2, 3])["restored"] is True
    assert m.backup_restore([1, 2], [1, 3])["restored"] is False
    assert m.backup_restore(None, [])["ok"] is False


def test_g3_comparison():
    r = m.comparison_report()
    assert r["systems"] == 3 and len(r["rows"]) == 3
    assert all("weakness" in row for row in r["rows"])
    assert r["live_allowed"] is False


def test_g4_paper_30day_only_net_hodl():
    r = m.paper_30day(-0.139, -18.16, 30)
    assert r["fields"] == ["net", "hodl"] and r["verdict"] == "NO-GO"
    assert r["days"] == 30 and r["live_allowed"] is False
    assert m.paper_30day(5.0, 1.0, 30)["verdict"] == "GO-ADAYI"
    assert m.paper_30day(None, 1.0, 30)["ok"] is False


def test_g5_release_lock():
    assert m.release_lock(True, True, requested=True)["allowed"] is True
    assert m.release_lock(True, True, requested=False)["allowed"] is False
    assert m.release_lock(False, True, requested=True)["allowed"] is False
    r = m.release_lock(True, True, requested=True)
    assert "stable" in r["tag"] and r["live_allowed"] is False
