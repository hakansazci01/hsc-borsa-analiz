# -*- coding: utf-8 -*-
"""Kullanıcı kararı kaydı: bilinçli, açık, gerçek kapıyı açmaz."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app_pages" / "kullanici_karari.py"


def test_decision_page_never_opens_gate():
    text = PAGE.read_text(encoding="utf-8")
    for needed in ("Nelerde gerçek emir verebilirsiniz?",
                   "Emir sınırlarını siz belirleyin", '"real_order_sent": False',
                   '"gate_changed": False', "NO-GO", "KARARIMI KAYDET",
                   "GERÇEK EMİRİ GÖNDER"):
        assert needed in text
    assert "allow_real_orders" not in text


def test_page_registered():
    nav = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/kullanici_karari.py" in nav
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Kullanıcı Kararı" in readme
