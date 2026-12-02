"""Meta 32. parti — son denetim testleri."""

from __future__ import annotations

from ui import meta_tasks_batch32 as m


def test_g1_final_audit():
    good = [{"desc": f"Eklenti {i}", "works": True} for i in range(12)]
    r = m.final_audit_report(good)
    assert r["complete"] is True and r["plugins"] == 12
    bad = [{"desc": "x", "works": False}] * 12
    assert m.final_audit_report(bad)["complete"] is False
    assert m.final_audit_report(None)["ok"] is False


def test_g2_final_mobile():
    assert m.final_mobile(["a"], ["g"])["sade"] is True
    assert m.final_mobile([], ["g"])["sade"] is False


def test_g3_final_lock():
    assert m.final_lock(0, False)["locked"] is True
    assert m.final_lock(1, False)["locked"] is False
    assert m.final_lock(0, True)["locked"] is False


def test_g4_final_login():
    assert m.final_login(True, False)["works"] is True
    assert m.final_login(False, True)["works"] is True
    assert m.final_login(False, False)["works"] is False


def test_g5_all():
    assert m.all_plugins({"denetim": True, "mobil": True, "kilit": True, "giris": True})["all_work"] is True
