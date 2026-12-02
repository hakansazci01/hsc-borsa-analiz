"""Vergi/muhasebe testleri — senaryo, canlı YOK."""

from __future__ import annotations

from ui import tax_accounting as tx


def test_after_tax_net():
    r = tx.after_tax_net(60, 40, 0.20)
    assert r["ok"] is True and r["pre_tax_bps"] == 20
    assert r["tax_bps"] == 4 and r["post_tax_bps"] == 16
    loss = tx.after_tax_net(30, 50, 0.20)
    assert loss["tax_bps"] == 0 and loss["post_tax_bps"] == -20
    deductible = tx.after_tax_net(30, 50, 0.20, losses_deductible=True)
    assert deductible["tax_bps"] < 0
    assert tx.after_tax_net(None, 40)["ok"] is False
    assert tx.after_tax_net(60, 40, 2.0)["ok"] is False


def test_annual_and_burden():
    rows = [{"gross_bps": 60, "cost_bps": 40}, {"gross_bps": 30, "cost_bps": 50}]
    a = tx.annual_liability(rows, 0.20)
    assert a["ok"] is True and a["taxable_trades"] == 1 and a["total_tax_bps"] == 4
    assert tx.annual_liability([])["ok"] is False
    b = tx.reporting_burden(40)
    assert b["records"] == 80 and b["automation_needed"] is True
    assert tx.reporting_burden(-1)["ok"] is False


def test_audit_never_go():
    a = tx.audit(60, 40, 40)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["post_tax_bps"] <= a["pre_tax_bps"]
    assert a["live_allowed"] is False
