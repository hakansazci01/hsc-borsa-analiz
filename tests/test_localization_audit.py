"""Yerelleştirme testleri — canlı YOK."""

from __future__ import annotations

from ui import localization_audit as la


def test_term():
    t = la.term("no_go", "en")
    assert t["ok"] is True and t["value"] == "NO-GO"
    assert la.term("yok")["ok"] is False
    assert la.term("no_go", "de")["ok"] is False


def test_consistency_and_audit():
    c = la.check_consistency()
    assert c["ok"] is True and c["consistent"] is True
    bad = la.check_consistency({"edge": {"en": ""}})
    assert bad["consistent"] is False
    a = la.audit()
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
