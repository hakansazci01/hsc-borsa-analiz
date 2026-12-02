"""Meta 24. parti — eklenti açıklama ve çalışıyor kanıt testleri."""

from __future__ import annotations

from ui import meta_tasks_batch24 as m


def test_g1_descriptions():
    r = m.plugin_descriptions(list(m.PLUGIN_DESCRIPTIONS.keys()))
    assert r["all_described"] is True and r["plugins"] == 5
    assert m.plugin_descriptions(list(m.PLUGIN_DESCRIPTIONS.keys()) + ["x"])["all_described"] is False
    assert m.plugin_descriptions(None)["ok"] is False


def test_g2_hodl_works():
    r = m.works_hodl(-0.216, -18.162)
    assert r["works"] is True and r["grid_net"] == -0.216
    assert m.works_hodl(0, -18.162)["works"] is False


def test_g3_daily_works():
    assert m.works_daily(-0.216, -18.162, "net<=0")["works"] is True
    assert m.works_daily(-0.1, -18.162, "net<=0")["works"] is False


def test_g4_fee_works():
    assert m.works_fee(0.10, [1, 2])["works"] is True
    assert m.works_fee(0.09, [1, 2])["works"] is False
    assert m.works_fee(0.10, [])["works"] is False


def test_g5_all_work_and_return():
    r = m.all_plugins_work({"hodl": True, "daily": True, "fee": True})
    assert r["all_work"] is True and r["return_to_meta"] is True
    assert m.all_plugins_work({"hodl": False})["all_work"] is False
