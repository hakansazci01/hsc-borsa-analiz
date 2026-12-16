"""P0-30 — net hesabi dogrulama."""
from __future__ import annotations

from ui import net_hesabi as nh
from ui import panel_gerceklik as pg


def test_bilinen_sayilar():
    assert nh.net_pct(10000, 11000) == 10.0
    assert nh.net_yuzde(10000, 11000) == 10.0


def test_baslangic_yoksa_none():
    assert nh.net_pct(None, 11000) is None
    assert nh.net_pct(10000, None) is None


def test_kasa_sifir_bolme_yok():
    # exception yok
    assert nh.net_pct(0, 11000) is None


def test_panel_ayni_sayi():
    # kaynak yok -> panel "—" gösterir; hesap None
    assert pg.net_pct() is None


def test_ters_isaret():
    assert nh.net_pct(10000, 9000) == -10.0


def test_aliaslar():
    assert nh.hesapla_net(10000, 11000) == 10.0
    assert nh.net_hesapla(10000, 11000) == 10.0
    assert nh.calculate_net(10000, 11000) == 10.0
