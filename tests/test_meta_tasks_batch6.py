"""Meta 6. parti — kağıt/uyarı/kurtarma/temizlik/mobil testleri (canlı YOK)."""

from __future__ import annotations

from ui import meta_tasks_batch6 as m


def test_g1_paper_run_logs_every_decision():
    ds = [{"action": "AL"}, {"action": "BEKLE"}, "gecersiz"]
    r = m.paper_run(ds, age_min=10)
    assert r["ok"] is True and r["count"] == 2 and r["skipped"] == 1
    assert all(x["paper"] and x["net_only"] for x in r["logged"])
    assert r["orders_placed"] == 0
    assert m.paper_run(ds, age_min=30)["ok"] is False


def test_g2_transition_notice_never_silent():
    r = m.transition_notice("DEVAM", "DURAKLAT", "net<=0")
    assert r["notice_required"] is True and r["silent"] is False
    assert "net<=0" in r["message"]
    assert m.transition_notice("DEVAM", "DURAKLAT", "")["silent"] is False
    assert m.transition_notice("X", "Y", "")["notice_required"] is False
    k = m.transition_notice("DURAKLAT", "KAPAT", "bakiye")
    assert k["level"] == "KAPAT"


def test_g3_recovery_no_duplicate_order():
    cp = {"id": "c1", "state": "DURAKLAT", "order_id": "ord-1"}
    r = m.recovery_plan(cp, [])
    assert r["resend_required"] is True and r["duplicate"] is False
    r2 = m.recovery_plan(cp, ["ord-1"])
    assert r2["resend_required"] is False and r2["duplicate"] is True
    assert r2["live_allowed"] is False


def test_g4_dead_code_report_only_reports():
    r = m.dead_code_report(["a", "b", "c"], ["a", "c"])
    assert r["dead"] == ["b"] and r["dead_count"] == 1
    assert "silme" in r["action"]
    assert r["live_allowed"] is False


def test_g5_mobile_screen_three_fields():
    r = m.mobile_screen("duraklat", -0.139, "net<=0 ve DSR<0.5")
    assert set(r.keys()) == {"durum", "net_kar", "neden", "fields", "live_allowed"}
    assert r["durum"] == "DURAKLAT" and r["fields"] == 3
    assert r["live_allowed"] is False
