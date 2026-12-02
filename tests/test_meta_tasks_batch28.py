"""Meta 28. parti — katalog/kanıt/görsel/kilit testleri."""

from __future__ import annotations

from ui import meta_tasks_batch28 as m


def test_g1_catalog():
    c = m.catalog()
    assert c["count"] == 12 and "net_vs_hodl" in c["entries"]
    assert all(v for v in c["entries"].values())


def test_g2_catalog_works():
    full = {k: True for k in m.CATALOG}
    assert m.catalog_works(full)["all_work"] is True
    partial = {k: True for k in list(m.CATALOG)[:3]}
    r = m.catalog_works(partial)
    assert r["all_work"] is False and len(r["missing"]) == 9
    assert m.catalog_works(None)["ok"] is False


def test_g3_visual():
    assert m.visual_consistency([m.CARD_STYLE, m.CARD_STYLE])["consistent"] is True
    assert m.visual_consistency([m.CARD_STYLE, {}])["consistent"] is False


def test_g4_locked():
    flags = {k: False for k in m.CATALOG}
    assert m.locked_in_monitoring(flags)["locked"] is True
    flags["arama"] = True
    r = m.locked_in_monitoring(flags)
    assert r["locked"] is False and "arama" in r["violations"]
    assert r["live_allowed"] is False


def test_g5_all():
    assert m.all_plugins({"katalog": True, "gorsel": True, "kilit": True})["all_work"] is True
