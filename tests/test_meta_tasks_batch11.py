"""Meta 11. parti — haftalık/güvenlik/hız/maker karşılaştırma testleri."""

from __future__ import annotations

from ui import meta_tasks_batch11 as m


def test_g1_weekly_only_three():
    r = m.weekly_summary(-0.071, -18.162, "duraklat")
    assert set(r.keys()) == {"net", "hodl", "durum", "fields", "live_allowed"}
    assert r["net"] == "-0.0710%" and r["fields"] == 3


def test_g2_secret_free():
    assert m.secret_free_scan(["x = 1", "normal kod"])["clean"] is True
    r = m.secret_free_scan(["api_key='abcdefghijklmnop'"])
    assert r["clean"] is False and r["hits"] == 1
    assert m.secret_free_scan(None)["ok"] is False


def test_g3_startup_guard():
    assert m.startup_guard(1.2)["warn"] is False
    assert m.startup_guard(2.5)["warn"] is True
    assert m.startup_guard("x")["ok"] is False


def test_g4_maker_comparison():
    r = m.maker_comparison()
    assert len(r["rows"]) == 3
    assert r["rows"][0]["maker_pct"] == 0.10
    assert r["rows"][1]["maker_pct"] == 0.09
    assert "dogrulanmadi" in r["caveat"]
    assert r["live_allowed"] is False


def test_g5_v12_backlog_not_applied():
    b = m.v12_backlog()
    assert b["version"] == "v1.2" and len(b["items"]) == 5
    assert b["applied"] is False and b["live_allowed"] is False
