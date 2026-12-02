"""Meta 36. parti — audit/katalog/gorsel/kilit testleri."""

from __future__ import annotations

from ui import meta_tasks_batch36 as m


def test_g1_audit_catalog():
    r = m.audit_catalog(list(m.FILES.keys()))
    assert r["described"] == 6 and r["files"] == 6
    assert m.audit_catalog(None)["ok"] is False


def test_g2_final_plugin_catalog():
    good = {k: {"desc": "açıklama", "works": True} for k in m.PLUGINS}
    assert m.final_plugin_catalog(good)["all_documented"] is True
    assert m.final_plugin_catalog({})["ok"] is False


def test_g3_visual():
    assert m.visual_final([m.CARD, m.CARD])["consistent"] is True
    assert m.visual_final([m.CARD, {}])["consistent"] is False


def test_g4_lock():
    assert m.final_lock(0, False)["locked"] is True
    assert m.final_lock(1, False)["locked"] is False


def test_g5_all():
    assert m.all_plugins({"audit": True, "katalog": True, "gorsel": True, "kilit": True})["all_work"] is True
