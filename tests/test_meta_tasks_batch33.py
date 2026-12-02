"""Meta 33. parti — rapor/mobil/saatlik kilit/giriş testleri."""

from __future__ import annotations

from ui import meta_tasks_batch33 as m


def test_g1_report_display():
    r = m.report_display(dict(m.ENTRIES))
    assert r["all"] is True and r["shown"] == 12
    assert m.report_display({"a": ""})["all"] is False


def test_g2_mobile():
    assert m.final_mobile_visual(["a"], ["g"])["sade"] is True
    assert m.final_mobile_visual([], ["g"])["sade"] is False


def test_g3_hourly_lock():
    assert m.hourly_lock([False] * 12)["locked"] is True
    assert m.hourly_lock([False, True])["locked"] is False


def test_g4_full_login():
    pages = [f"p{i}" for i in range(27)]
    assert m.full_login(pages, True, False)["works"] is True
    assert m.full_login(pages[:3], True, False)["works"] is False
    assert m.full_login(pages, False, False)["works"] is False


def test_g5_all():
    assert m.all_plugins({"rapor": True, "mobil": True, "kilit": True, "giris": True})["all_work"] is True
