"""Meta 39. parti — güncellenmiş açıklama testleri."""

from __future__ import annotations

from ui import meta_tasks_batch39 as m


def test_g1_file_desc():
    assert m.file_desc(list(m.REQUIRED_FILES))["complete"] is True
    assert m.file_desc(["config.yaml"])["complete"] is False


def test_g2_catalog_desc():
    good = {f"p{i}": {"works": True} for i in range(5)}
    assert m.catalog_desc(good)["all_proven"] is True
    assert m.catalog_desc({"p": {"works": False}})["all_proven"] is False


def test_g3_visual_desc():
    pages = ["s"] * m.PAGES
    assert m.visual_desc(pages, "s")["consistent"] is True
    assert m.visual_desc(["s"], "s")["ok"] is False


def test_g4_daily_desc():
    good = [{"orders": 0, "live": False}]
    assert m.daily_desc(good)["logged"] is True
    assert m.daily_desc([{"orders": 1, "live": False}])["logged"] is False


def test_g5_all():
    assert m.all_plugins({"dosya": True, "katalog": True, "gorsel": True, "izleme": True})["all_work"] is True
