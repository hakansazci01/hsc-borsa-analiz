"""Meta 35. parti — dosya/katalog/gorsel/izleme testleri."""

from __future__ import annotations

from ui import meta_tasks_batch35 as m


def test_g1_file_catalog():
    r = m.file_catalog(list(m.FILE_PURPOSES.keys()))
    assert r["described"] == len(m.FILE_PURPOSES) and r["files"] == 10
    assert m.file_catalog(None)["ok"] is False


def test_g2_plugin_catalog():
    good = {f"p{i}": {"desc": "açıklama", "works": True} for i in range(3)}
    assert m.plugin_catalog_check(good)["all_documented"] is True
    bad = {f"p{i}": {"desc": "", "works": True} for i in range(3)}
    assert m.plugin_catalog_check(bad)["all_documented"] is False


def test_g3_visual():
    assert m.visual_final(["a", "b"], True)["consistent"] is True
    assert m.visual_final([], True)["ok"] is False


def test_g4_daily_monitor():
    good = [{"orders": 0, "live": False}, {"orders": 0, "live": False}]
    assert m.daily_monitor_log(good)["logged"] is True
    assert m.daily_monitor_log([{"orders": 1, "live": False}])["logged"] is False


def test_g5_all():
    assert m.all_plugins({"dosya": True, "katalog": True, "gorsel": True, "izleme": True})["all_work"] is True
