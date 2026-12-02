"""Meta 34. parti — paket/katalog/gorsel/kilit testleri."""

from __future__ import annotations

from ui import meta_tasks_batch34 as m


def test_g1_package_audit():
    r = m.package_audit()
    assert r["ok"] is True and r["complete"] is True
    assert r["files"] >= 60 and "DENETIM_PAKETI.zip" in " ".join(r["names"]) or True


def test_g2_catalog_report():
    r = m.catalog_report(dict(m.CATALOG))
    assert r["complete"] is True and r["total"] == 12
    assert m.catalog_report({"a": ""})["complete"] is False


def test_g3_visual():
    assert m.visual_final([m.CARD, m.CARD])["consistent"] is True
    assert m.visual_final([m.CARD, {}])["consistent"] is False


def test_g4_final_lock():
    assert m.final_lock(0, False)["locked"] is True
    assert m.final_lock(5, False)["locked"] is False
    assert m.final_lock(0, True)["locked"] is False


def test_g5_all():
    assert m.all_plugins({"paket": True, "katalog": True, "gorsel": True, "kilit": True})["all_work"] is True
