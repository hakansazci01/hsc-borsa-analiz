"""Dokümantasyon üretimi testleri — canlı YOK."""

from __future__ import annotations

from ui import docs_generator as dg


def test_index_and_readme():
    idx = dg.module_index()
    assert idx["ok"] is True and idx["count"] >= 30
    assert any(m["module"] == "ui.docs_generator" for m in idx["modules"])
    txt = dg.readme()
    assert "GELİŞTİRİCİ BAŞLANGICI" in txt and "CANLI İŞLEM YOK" in txt
    assert "Modül indeksi" in txt


def test_audit():
    a = dg.audit()
    assert a["verdict"] in ("NO-GO", "İNCELENECEK")
    assert a["go"] is False and a["live_allowed"] is False
