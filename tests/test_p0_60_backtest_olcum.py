"""P0-60 — backtest ölçüm çekirdeği testleri (ağ yok, sabit veri)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
_SRC = ROOT / "scripts" / "p0_60_backtest_olcum.py"


def _modul():
    spec = importlib.util.spec_from_file_location("p060_olcum", _SRC)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_ucret_nete_yansir():
    mod = _modul()
    # config risk: komisyon 0.15% x2 + spread 0.10% + kayma 0.10% x2 = 0.60%
    risk = {"risk": {"commission_pct": 0.0015, "spread_pct": 0.0010,
                     "slippage_pct": 0.0010, "tax_pct": 0.0,
                     "financing_pct": 0.0}}
    cost = mod.ucret_puani(risk)
    assert cost == pytest.approx(0.60)
    close = np.array([100.0, 100.0, 99.0, 102.0, 101.0, 99.0])
    atr = np.full(len(close), 1.0)
    atr_pct = atr / close * 100.0
    a = mod.simule(close, atr, atr_pct, 1.0, 1.0, cost_pct=0.2, start=0, end=len(close))
    b = mod.simule(close, atr, atr_pct, 1.0, 1.0, cost_pct=0.6, start=0, end=len(close))
    assert len(a) == len(b) > 0
    for x, y in zip(a, b):
        assert x - y == pytest.approx(0.4)
    oa, ob = mod.ozet(a, 0.2), mod.ozet(b, 0.6)
    assert oa["net_toplam_puan"] - ob["net_toplam_puan"] == pytest.approx(
        0.4 * len(a))


def test_kazanan_kaybeden_profit_factor_ve_drawdown():
    mod = _modul()
    o = mod.ozet([2.0, -1.0, 3.0, -2.0], cost_pct=0.5)
    assert o["islem"] == 4
    assert o["net_toplam_puan"] == pytest.approx(2.0)
    assert o["ortalama_net"] == pytest.approx(0.5)
    assert o["kazanan"] == 2 and o["kaybeden"] == 2
    assert o["profit_factor"] == pytest.approx(5.0 / 3.0, rel=1e-6)
    assert o["en_buyuk_tek_kayip"] == pytest.approx(-2.0)
    # kümülatif [2, 1, 4, 2] -> tepe 4, çukur 2 => maxDD 2
    assert o["maks_dusus_puan"] == pytest.approx(2.0)
    assert o["ucret_toplam_puan"] == pytest.approx(2.0)
    assert o["toplam_kayip_puan"] == pytest.approx(3.0)
    assert o["ucretin_toplam_kayba_orani"] == pytest.approx(2.0 / 3.0)

    bos = mod.ozet([], 0.5)
    assert bos["islem"] == 0
    assert bos["net_toplam_puan"] is None
    assert bos["profit_factor"] is None
    assert bos["ucretin_toplam_kayba_orani"] is None


def test_sabit_veri_tekrarlanabilir():
    mod = _modul()
    close = np.array([100.0, 100.0, 98.0, 99.5, 100.5, 98.5, 99.0, 97.5, 98.0])
    atr = np.full(len(close), 1.0)
    atr_pct = atr / close * 100.0
    kw = dict(cost_pct=0.6, cikis_modu="yeni", giris_kapisi=True,
              max_loss_pct=0.05, start=0, end=len(close))
    a = mod.simule(close, atr, atr_pct, 1.2, 1.0, **kw)
    b = mod.simule(close, atr, atr_pct, 1.2, 1.0, **kw)
    assert a == b
    assert mod.ozet(a, 0.6) == mod.ozet(b, 0.6)


def test_giris_kapisi_yuksek_atr_girisini_engeller():
    mod = _modul()
    assert mod.giris_izinli(100.0, 1.0, 0.006, max_loss_pct=0.05) is True
    assert mod.giris_izinli(100.0, 4.0, 0.006, max_loss_pct=0.05) is False
    # yüksek ATR serisinde kapı kapalıyken işlem yok, kapı açıkken var
    close = np.array([100.0, 100.0, 90.0, 92.0, 89.0, 95.0])
    atr = np.full(len(close), 40.0)       # atr_pct ~ %40 -> ilk stop > %5
    atr_pct = atr / close * 100.0
    kapisiz = mod.simule(close, atr, atr_pct, 1.0, 1.0, cost_pct=0.6,
                         giris_kapisi=False, start=0, end=len(close))
    kapili = mod.simule(close, atr, atr_pct, 1.0, 1.0, cost_pct=0.6,
                        giris_kapisi=True, start=0, end=len(close))
    assert kapisiz and not kapili


def test_eski_kural_karli_stopu_atlar_yeni_kapatir():
    mod = _modul()
    # giriş 98; ATR %0.2 (r=%0.49); maliyet dahil başabaş tabanı 98.588.
    # Fiyat 98.5: yeni stop (98.588) kârdayken kapatır; eski stop 98.098
    # olduğu için tetiklenmez, eski kural 98.0'de zararla kapatır.
    close = np.array([100.0, 100.0, 98.0, 98.5, 98.0])
    atr = np.full(len(close), 0.2 * 98.0 / 100.0)
    atr_pct = np.full(len(close), 0.2)
    yeni = mod.simule(close, atr, atr_pct, 1.0, 2.0, cost_pct=0.6,
                      cikis_modu="yeni", start=0, end=len(close), detay=True)
    eski = mod.simule(close, atr, atr_pct, 1.0, 2.0, cost_pct=0.6,
                      cikis_modu="eski", start=0, end=len(close), detay=True)
    assert yeni and eski
    assert yeni[0]["neden"] == "stop" and yeni[0]["cikis"] == pytest.approx(98.5)
    assert eski[0]["cikis"] != pytest.approx(98.5)
    assert eski[0]["cikis_bar"] > yeni[0]["cikis_bar"]
