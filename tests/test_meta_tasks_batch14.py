"""Meta 14. parti — GO koşulları ve son teslim testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch14 as m


def test_g1_go_gate_all_conditions():
    r = m.go_gate(1.0, 40, 0.98, 0.05, True, True, True)
    assert r["go"] is True and r["failed"] == []
    bad = m.go_gate(-0.2, 10, 0.3, 0.4, False, False, False)
    assert bad["go"] is False and len(bad["failed"]) == 7
    assert m.go_gate(None, 40, 0.98, 0.05, True, True, True)["ok"] is False


def test_g2_condition_monitor():
    r = m.condition_monitor(0.08, 0.10)
    assert r["improved"] is True and "iyilesdi" in r["reason"]
    assert m.condition_monitor(0.15, 0.15)["improved"] is False
    assert m.condition_monitor(None, 0.1)["alert"] is True


def test_g3_todo_scan():
    assert m.todo_scan(["temiz kod", "x=1"])["clean"] is True
    r = m.todo_scan(["# TODO bir şey"])
    assert r["clean"] is False and "TODO" in r["tags"]
    assert m.todo_scan(None)["ok"] is False


def test_g4_stable_backup():
    assert m.stable_backup(["a", "b"], ["b", "a"])["verified"] is True
    assert m.stable_backup(["a"], ["b"])["verified"] is False
    assert m.stable_backup([], [])["verified"] is False


def test_g5_final_summary():
    r = m.final_summary("DURAKLAT", -0.216, "Yeni görev bekleniyor")
    assert set(r.keys()) == {"durum", "net", "siradaki_is", "fields", "live_allowed"}
    assert r["durum"] == "DURAKLAT" and r["net"] == "-0.2160%"
    assert r["fields"] == 3 and r["live_allowed"] is False
