"""Meta 26. parti — açıklama ve görsel dil testleri."""

from __future__ import annotations

from ui import meta_tasks_batch26 as m


def test_g1_weekly_desc():
    r = m.plugin_desc("haftalik", {"net": -0.216})
    assert r["works"] is True and "haftalık" in r["description"].lower()
    assert m.plugin_desc("haftalik", {})["works"] is False
    assert m.plugin_desc("yok", 1)["ok"] is False


def test_g2_settings_guest():
    r = m.settings_guest(True, True)
    assert r["blocked"] is True and r["guest"] is True
    assert m.settings_guest(False, True)["blocked"] is False


def test_g3_export_csv():
    r = m.export_csv([1, 2])
    assert r["downloaded"] is True and r["rows"] == 2
    assert m.export_csv([])["ok"] is False


def test_g4_same_style():
    good = [f"{m.DOC_STYLE['prefix']}Açıklama{m.DOC_STYLE['suffix']}"]
    assert m.same_doc_style(good)["consistent"] is True
    assert m.same_doc_style(["ham metin"])["consistent"] is False


def test_g5_all():
    assert m.all_plugins({"haftalik": True, "ayarlar": True, "csv": True})["all_work"] is True
    assert m.all_plugins({"haftalik": False})["all_work"] is False
