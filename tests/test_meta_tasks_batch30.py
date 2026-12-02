"""Meta 30. parti — mobil katalog/detay/gorsel/kilit testleri."""

from __future__ import annotations

from ui import meta_tasks_batch30 as m


def test_g1_mobile_catalog():
    r = m.mobile_catalog(list(m.PLUGINS.keys()))
    assert r["all_visible"] is True and r["total"] == 12
    assert m.mobile_catalog(["net_vs_hodl"])["all_visible"] is False
    assert m.mobile_catalog(None)["ok"] is False


def test_g2_detail_evidence():
    r = m.detail_evidence("izleme")
    assert r["works"] is True and "fee" in r["description"]
    assert m.detail_evidence("yok")["ok"] is False


def test_g3_visual():
    assert m.visual_consistency([m.CARD, m.CARD])["consistent"] is True
    assert m.visual_consistency([m.CARD, {}])["consistent"] is False


def test_g4_lock():
    flags = {k: False for k in m.PLUGINS}
    assert m.catalog_lock(flags)["locked"] is True
    flags["arama"] = True
    r = m.catalog_lock(flags)
    assert r["locked"] is False and "arama" in r["violations"]


def test_g5_all():
    assert m.all_plugins({"mobil": True, "detay": True, "kilit": True})["all_work"] is True
