"""DCA kural katmanı testleri (emir YOK)."""
from __future__ import annotations

import pytest

from ui import dca_strategy as d


def test_giris_gerekli():
    assert d.giris_gerekli(0) is True
    assert d.giris_gerekli(6) is True
    assert d.giris_gerekli(12) is True
    assert d.giris_gerekli(5) is False
    assert d.giris_gerekli(6, her=0) is False
    assert d.giris_gerekli(-6) is False


def test_ortalama_maliyet():
    assert d.ortalama_maliyet(1.0, 100.0, 1.0, 90.0) == pytest.approx(95.0)
    assert d.ortalama_maliyet(0.0, 0.0, 2.0, 50.0) == pytest.approx(50.0)
    assert d.ortalama_maliyet(0.0, 0.0, 0.0, 50.0) == 0.0
    assert d.ortalama_maliyet(1.0, 100.0, 0.0, 90.0) == pytest.approx(100.0)


def test_cikis_karari():
    cik, neden = d.cikis_karari(100.0, 103.5, 1)
    assert cik is True and "hedef" in neden
    cik2, neden2 = d.cikis_karari(100.0, 100.5, d.VARSAYILAN_MAX_BAR)
    assert cik2 is True and "bar" in neden2
    cik3, _ = d.cikis_karari(100.0, 100.5, 2)
    assert cik3 is False
    assert d.cikis_karari(0.0, 100.0, 2)[0] is False
    assert d.cikis_karari(100.0, 0.0, 2)[0] is False


def test_analiz_sadece_oneri():
    a = d.analiz()
    assert a["verdict"] == "ONERI"
    assert a["paper_only"] is True and a["live_allowed"] is False
