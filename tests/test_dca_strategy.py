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


def test_motor_turu_alim_cikis_ve_idempotent():
    bar = {"ts": 1000.0, "fiyat": 100.0}

    def getter(sym):
        return [[bar["ts"] * 1000, 0, 0, 0, bar["fiyat"], 0]]

    durum: dict = {}
    e1, k1 = d.motor_turu(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert any("DCA AL" in x for x in e1) and not k1
    assert durum["BTCUSDT"]["adet"] == 1.0
    # aynı barda tekrar alım YOK (idempotent)
    e2, _ = d.motor_turu(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert e2 == []
    # 6. bara kadar ilerle; 6. barda ikinci alım
    for i in range(1, 7):
        bar["ts"] = 1000.0 + i * 14400
        bar["fiyat"] = 99.0
        eylem, _ = d.motor_turu(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert any("DCA AL" in x for x in eylem)
    assert durum["BTCUSDT"]["adet"] == 2.0
    assert durum["BTCUSDT"]["ortalama"] == pytest.approx(99.5)
    # hedef üstü fiyat → kapanış kaydı ve durum silinir
    bar["ts"] += 14400
    bar["fiyat"] = 103.0
    e3, k3 = d.motor_turu(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert "BTCUSDT" not in durum
    assert k3 and k3[0]["reason"].startswith("dca:")
    assert k3[0]["net_pct"] == pytest.approx(3.5176, abs=1e-3)


def test_motor_turu_veri_yoksa_atlar():
    durum: dict = {}
    e, k = d.motor_turu(durum, semboller=("BTCUSDT",), bar_getter=lambda s: [])
    assert e == [] and k == [] and durum == {}


def test_motor_turu_detay_alim_ve_mae_mfe():
    bar = {"ts": 1000.0, "fiyat": 100.0}

    def getter(sym):
        return [[bar["ts"] * 1000, 0, 0, 0, bar["fiyat"], 0]]

    durum: dict = {}
    d1 = d.motor_turu_detay(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert d1["alimlar"] and d1["alimlar"][0]["symbol"] == "BTCUSDT"
    bar["ts"] += 14400
    bar["fiyat"] = 97.0
    d.motor_turu_detay(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert durum["BTCUSDT"]["mae"] <= -3.0   # acı ölçüldü
    bar["ts"] += 14400
    bar["fiyat"] = 104.0
    d2 = d.motor_turu_detay(durum, semboller=("BTCUSDT",), bar_getter=getter)
    assert d2["kapanan"], "hedefte kapanmalı"
    kayit = d2["kapanan"][0]
    assert kayit["mfe_pct"] >= 4.0
    assert kayit["mae_pct"] <= -3.0
    assert kayit["net_pct"] == 4.0
