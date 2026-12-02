# -*- coding: utf-8 -*-
"""::DEV99 — karar/kanıt terimlerinin sade açıklaması (PC + mobil aynı)."""
from __future__ import annotations

from pathlib import Path

from ui import decision_help as dh

ROOT = Path(__file__).resolve().parent.parent


def test_concepts_and_safety():
    s = dh.snapshot()
    for name in ("NET sonuç", "NO-GO", "DSR", "PBO", "HODL", "Edge kanıtı",
                 "Fiyat alarmı", "Paper vs gerçek"):  # ::DEV162/167
        assert name in s["concepts"]
        c = dh.card(name)
        assert len(c["ne_demek"]) > 10 and c["verdict"] == "NO-GO"
    assert s["go"] is False and s["live_allowed"] is False
    assert "Açıklama yok" in dh.card("yok")["ne_demek"]


def test_disclosure_states_paper_limits():
    """::DEV167 — araştırma: paper sonuçlar gerçek performansı garanti etmez."""
    src = (ROOT / "ui" / "disclosure.py").read_text(encoding="utf-8")
    assert "Kurgusal sonuçlar gerçek hesapta aynen tekrarlanmaz" in src
    assert "simüle dolumlar gerçek koşullardan daha iyi olabilir" in src


def test_pages_wired():
    for name in ("kar_merkezi.py", "portfoy.py", "anlik.py"):
        src = (ROOT / "app_pages" / name).read_text(encoding="utf-8")
        assert "decision_help" in src
