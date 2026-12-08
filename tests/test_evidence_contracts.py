"""KÂR MERKEZİ kanıt bloğu sözleşme testleri — sayfanın okuduğu alanlar.

Meta ::ONAY21-23: audit() fonksiyonları alt katmanın alanlarını düşürmemeli;
düşürürse sayfanın tamamı 'Kanıt paneli yüklenemedi' ile çöker.
"""

from __future__ import annotations

from ui import decision_ledger as dl
from ui import post_merge_errors as pme
from ui import post_merge_scale as pms
from ui import post_merge_tco as pmtc
from ui import post_merge_value as pmv
from ui import scalability as sca


def test_decision_ledger_exposes_coverage_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "LEDGER_PATH", tmp_path / "ledger.jsonl")
    a = dl.audit(["a", "b"])
    assert a["expected"] == 2 and a["recorded"] == 0
    assert a["missing"] == ["a", "b"] and a["malformed"] == 0
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False


def test_post_merge_scale_exposes_projection(tmp_path):
    a = pms.audit()
    assert "projected_100_verify_min" in a
    assert a["projected_100_verify_min"] >= 0
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False


def test_scalability_contract():
    a = sca.audit()
    assert a["render_ms"] >= 0 and a["verify_min"] >= 0
    assert a["live_allowed"] is False


def test_post_merge_fields_read_by_kar_merkezi():
    """Sayfanın okuduğu tüm alanlar audit() içinde bulunmalı (::ONAY23)."""
    e = pme.audit()
    assert e["after"] >= 0 and e["errors"] >= 0 and e["verdict"] == "NO-GO"
    t = pmtc.audit()
    assert t["cost_before_tl"] >= 0 and t["cost_after_tl"] >= 0
    assert t["saved_tl"] >= 0 and t["verdict"] == "NO-GO"
    v = pmv.audit()
    assert v["before_controls"] > 0 and v["after_controls"] > 0
    assert v["verdict"] == "NO-GO" and v["live_allowed"] is False
