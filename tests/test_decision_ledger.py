"""Karar defteri testleri — denetim izi, canlı YOK."""

from __future__ import annotations

from ui import decision_ledger as dl


def test_record_and_trace(tmp_path, monkeypatch):
    p = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(dl, "LEDGER_PATH", p)
    r = dl.record("grid_pnl", "NO-GO", {"pnl": -275}, "trendde envanter", inputs={"bars": 300})
    assert r["ok"] is True
    t = dl.trace("grid_pnl")
    assert t["ok"] is True and t["latest_verdict"] == "NO-GO"
    assert t["entries"][0]["evidence"]["pnl"] == -275
    assert dl.trace("yok")["ok"] is False
    assert dl.record("", "NO-GO", {}, "")["ok"] is False


def test_coverage_and_audit(tmp_path, monkeypatch):
    p = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(dl, "LEDGER_PATH", p)
    expected = ["grid_pnl", "maliyet_rejimi", "var_cvar"]
    for name in expected[:2]:
        dl.record(name, "NO-GO", {"ok": True}, "kanıt var")
    c = dl.coverage(expected)
    assert c["complete"] is False and c["missing"] == ["var_cvar"]
    a = dl.audit(expected)
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["complete"] is False
    # KÂR MERKEZİ kanıt paneli bu alanları okur (::ONAY21 regressiyonu)
    assert a["expected"] == len(expected) and a["recorded"] == 2
    dl.record("var_cvar", "NO-GO", {"cvar": 0.038}, "kuyruk riski")
    assert dl.coverage(expected)["complete"] is True
    assert dl.audit(expected)["live_allowed"] is False
