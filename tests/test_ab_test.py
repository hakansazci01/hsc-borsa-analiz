"""A/B testi testleri — canlı YOK."""

from __future__ import annotations

from ui import ab_test as ab


def test_assign_stable():
    a = ab.assign("hakan")
    assert a["ok"] is True and a["variant"] in ab.VARIANTS
    assert ab.assign("hakan")["variant"] == a["variant"]


def test_record_results_audit(tmp_path, monkeypatch):
    p = tmp_path / "ab.jsonl"
    monkeypatch.setattr(ab, "AB_PATH", p)
    assert ab.record("u", "sade", 5)["ok"] is True
    ab.record("u2", "sade", 4)
    ab.record("u3", "detayli", 2)
    assert ab.record("u", "x", 5)["ok"] is False
    r = ab.results()
    assert r["means"]["sade"] == 4.5 and r["winner"] == "sade"
    a = ab.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
