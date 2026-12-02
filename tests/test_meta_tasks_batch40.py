"""Meta 40. parti — güncellenmiş açıklama testleri."""

from __future__ import annotations

from ui import meta_tasks_batch40 as m


def test_g1_audit():
    good = {"plugins": 12, "described": 12, "works": 12, "complete": True}
    assert m.audit_updated(good)["complete"] is True
    assert m.audit_updated({})["ok"] is False


def test_g2_catalog():
    good = {f"p{i}": {"works": True} for i in range(3)}
    assert m.catalog_updated(good)["all_proven"] is True
    assert m.catalog_updated({"p": {"works": False}})["all_proven"] is False


def test_g3_visual():
    assert m.visual_updated(["s", "s"], "s")["consistent"] is True
    assert m.visual_updated(["s", "x"], "s")["consistent"] is False


def test_g4_lock():
    r = m.lock_updated(0, False)
    assert r["locked"] is True and "0 emir" in r["description"]
    assert m.lock_updated(1, False)["locked"] is False


def test_g5_all():
    assert m.all_plugins({"audit": True, "katalog": True, "gorsel": True, "kilit": True})["all_work"] is True
