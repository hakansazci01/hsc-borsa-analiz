"""Meta 38. parti — açıklama ve kanıt testleri."""

from __future__ import annotations

from ui import meta_tasks_batch38 as m


def test_g1_audit():
    good = {"plugins": 12, "described": 12, "works": 12, "complete": True}
    assert m.audit_plugin(good)["correct"] is True
    assert m.audit_plugin({})["ok"] is False


def test_g2_catalog():
    good = {"a": "Açıklama", "b": "Açıklama"}
    assert m.catalog_updated(good)["all_described"] is True
    assert m.catalog_updated({"a": ""})["all_described"] is False


def test_g3_visual():
    assert m.visual_updated(["s", "s"], "s")["consistent"] is True
    assert m.visual_updated(["s", "x"], "s")["consistent"] is False


def test_g4_lock():
    r = m.lock_plugin(0, False)
    assert r["locked"] is True and "0 emir" in r["description"]
    assert m.lock_plugin(1, False)["locked"] is False


def test_g5_all():
    assert m.all_plugins({"audit": True, "katalog": True, "gorsel": True, "kilit": True})["all_work"] is True
