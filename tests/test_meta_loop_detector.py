"""Kısır döngü tespiti testleri."""

from __future__ import annotations

from ui import meta_loop_detector as m


def test_detect_repetition():
    same = [["audit açıklaması güncelle"], ["audit açıklaması son kez güncelle"],
            ["audit kilit açıklaması güncelle"]]
    r = m.detect_repetition(same, threshold=3)
    assert r["loop"] is True and "YENİ YÖN" in r["action"]
    different = [["audit açıklaması"], ["yeni strateji hipotezi"]]
    assert m.detect_repetition(different, threshold=2)["loop"] is False
    assert m.detect_repetition([])["ok"] is False


def test_redundant_module_guard():
    r = m.redundant_module_guard(["meta_tasks_batch41"], ["meta_tasks_batch41", "ui_yeni"])
    assert r["blocked"] == ["meta_tasks_batch41"] and r["allowed"] == []
    r2 = m.redundant_module_guard(["ui_yeni"], ["meta_tasks_batch41"])
    assert r2["allowed"] == ["ui_yeni"]
