"""Meta 21. parti — mobil/export/animasyon/yedek/regresyon testleri."""

from __future__ import annotations

from ui import meta_tasks_batch21 as m


def test_g1_mobile_panel():
    r = m.mobile_panel({"durum": "DURAKLAT", "net": "-0,216", "neden": "net<=0"}, True)
    assert r["sade"] is True and len(r["fields"]) == 3
    assert m.mobile_panel({"durum": "x"}, True)["sade"] is False
    assert m.mobile_panel(None, True)["ok"] is False


def test_g2_export_report():
    r = m.export_report([{"net": -0.216}])
    assert r["format"] == "csv" and r["exported"] is True
    assert m.export_report([], "csv")["exported"] is False
    assert m.export_report([1], "pdf")["ok"] is False


def test_g3_loading_consistency():
    token = f"{m.LOADING_KEY}:{m.LOADING_MS}ms"
    assert m.loading_consistency({"a": token, "b": token})["consistent"] is True
    assert m.loading_consistency({"a": token, "b": "x"})["consistent"] is False
    assert m.loading_consistency(None)["ok"] is False


def test_g4_backup_button():
    r = m.backup_button()
    assert r["button"] == "Yedek Al" and r["live_allowed"] is False


def test_g5_full_regression():
    assert m.full_regression(True, True, True, True, True)["all_ok"] is True
    assert m.full_regression(True, False, True, True, True)["all_ok"] is False
