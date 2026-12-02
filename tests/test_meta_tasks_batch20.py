"""Meta 20. parti — arama/fee/grafik/bildirim/son akış testleri."""

from __future__ import annotations

from ui import meta_tasks_batch20 as m


def test_g1_search_filter():
    r = m.search_filter("btc", ["BTC_TRY", "ETH_TRY", "BTC_USDT"], "try")
    assert r["results"] == ["BTC_TRY"] and r["count"] == 1
    assert m.search_filter("", [], "")["ok"] is True
    assert m.search_filter("x", None)["ok"] is False


def test_g2_fee_table():
    r = m.fee_table()
    assert len(r["rows"]) == 2 and r["verdict"] == "NO-GO"
    assert r["rows"][0]["maker_pct"] == 0.10
    assert r["rows"][1]["net_pct"] == -0.166


def test_g3_chart_consistency():
    good = [{"name": "A", "color": m.CHART_COLOR, "font": m.CHART_FONT}]
    assert m.chart_consistency(good)["consistent"] is True
    bad = [{"name": "A", "color": "#f00", "font": "Arial"}]
    assert m.chart_consistency(bad)["consistent"] is False
    assert m.chart_consistency([])["ok"] is False


def test_g4_alert_panel():
    r = m.alert_panel(["FEE_YUKSEK", "SPREAD_YUKSEK"])
    assert r["shown"] == 2 and r["silent"] is False
    assert m.alert_panel([])["silent"] is True
    assert m.alert_panel(None)["ok"] is False


def test_g5_final_flow():
    r = m.final_flow(True, True, True, True, True)
    assert r["all_ok"] is True and r["live_opened"] is False
    assert m.final_flow(True, True, True, False, True)["all_ok"] is False
