"""Meta 9. parti — sürüm koruma ve kanıt testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch9 as m


def test_g1_version_guard():
    r = m.version_guard(m.STABLE_TAG)
    assert r["unchanged"] is True and r["alert"] is None
    bad = m.version_guard("v0.9")
    assert bad["ok"] is False and "UYARI" in bad["alert"]
    assert m.version_guard("v0.9", authorized=True)["ok"] is True


def test_g2_flaky_detector():
    assert m.flaky_detector(["pass", "pass", "pass"])["flaky"] is False
    f = m.flaky_detector(["pass", "fail", "pass"])
    assert f["flaky"] is True and "flaky" in f["reason"]
    assert m.flaky_detector(["pass"])["ok"] is False


def test_g3_no_profit_report_has_data():
    r = m.no_profit_report()
    assert r["net_pct"] == -0.071 and r["hodl_pct"] == -18.162
    assert r["cost_pct"] == 0.6 and r["verdict"] == "NO-GO"
    assert len(r["reasons"]) >= 3 and r["live_allowed"] is False


def test_g4_health_line_one_line():
    line = m.health_line(4, True, False)
    assert "\n" not in line and "süreç=4/4" in line
    assert "canlı=KAPALI" in line and "NO-GO" in line


def test_g5_backlog_not_applied():
    b = m.v11_backlog()
    assert b["version"] == "v1.1" and len(b["items"]) == 5
    assert b["applied"] is False and b["live_allowed"] is False
