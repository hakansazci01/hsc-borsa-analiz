"""Meta 37. parti — açıklama ve kanıt testleri."""

from __future__ import annotations

from ui import meta_tasks_batch37 as m


def test_g1_file_list():
    names = list(m.EXPECTED_FILES) + ["x"]
    assert m.file_list_plugin(names)["correct"] is True
    r = m.file_list_plugin(["config.yaml"])
    assert r["correct"] is False and "streamlit_app.py" in r["missing"]


def test_g2_catalog():
    good = {f"p{i}": {"works": True} for i in range(5)}
    assert m.catalog_plugin(good)["all_proven"] is True
    assert m.catalog_plugin({"p": {"works": False}})["all_proven"] is False


def test_g3_visual():
    assert m.visual_plugin(["a", "a"], "a")["consistent"] is True
    assert m.visual_plugin(["a", "b"], "a")["consistent"] is False


def test_g4_daily():
    good = [{"orders": 0, "live": False}, {"orders": 0, "live": False}]
    assert m.daily_monitor_plugin(good)["logged"] is True
    assert m.daily_monitor_plugin([{"orders": 1, "live": False}])["logged"] is False


def test_g5_all():
    assert m.all_plugins({"dosya": True, "katalog": True, "gorsel": True, "izleme": True})["all_work"] is True
