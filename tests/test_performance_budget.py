"""Performans bütçesi testleri — canlı YOK, emir YOK."""

from __future__ import annotations

from ui import performance_budget as pb


def test_classify_thresholds():
    assert pb.classify(2.0, "render")["status"] == "İÇİNDE"
    r = pb.classify(7.0, "render")
    assert r["over"] is True and r["warning"] is True and r["status"] == "AŞIM"
    v = pb.classify(200.0, "verify")
    assert v["over"] is False and v["budget_sec"] == pb.VERIFY_BUDGET_SEC
    assert pb.classify(400.0, "verify")["over"] is True
    assert pb.classify("x")["ok"] is False
    assert pb.classify(-1)["ok"] is False


def test_record_audit(tmp_path, monkeypatch):
    p = tmp_path / "budget.jsonl"
    monkeypatch.setattr(pb, "LEDGER_PATH", p)
    r1 = pb.record(2.0, "render")
    r2 = pb.record(9.0, "render")
    assert r1["over"] is False and r2["over"] is True
    a = pb.audit()
    assert a["records"] == 2 and a["breaches"] == 1
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
