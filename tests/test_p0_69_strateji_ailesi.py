"""P0-69 — strateji ailesi ölçüm çekirdeği testleri (ağ yok, sabit veri)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
_SRC = ROOT / "scripts" / "p0_69_strateji_ailesi.py"


def _modul():
    spec = importlib.util.spec_from_file_location("p069_olcum", _SRC)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_uzun_tutma_kurali():
    mod = _modul()
    # Ref 100, giriş düşüşü %1 → bar 2'de 99'dan giriş.
    # Hedef %1,8 → 100.782; bar 3 ve 4 hedef üstünde ama min tutma 3 bar.
    # Bar 5 (tutma=3) hedefte kapanır; maliyet 0,6 düşülür.
    close = np.array([100.0, 100.0, 99.0, 105.0, 106.0, 107.0, 108.0])
    atr = np.full(len(close), 1.0)
    atr_pct = atr / close * 100.0
    net = mod.simule_uzun_tutma(close, atr, atr_pct, 1.0, 1.5, 1.8,
                                min_hold_bars=3, cost_pct=0.6,
                                giris_kapisi=False, start=0, end=len(close))
    assert len(net) == 1
    assert net[0] == pytest.approx((107.0 / 99.0 - 1.0) * 100.0 - 0.6,
                                   abs=1e-6)
    # Aynı seri, min tutma 1 bar olsa bar 3'te (105) kapanırdı.
    net1 = mod.simule_uzun_tutma(close, atr, atr_pct, 1.0, 1.5, 1.8,
                                 min_hold_bars=1, cost_pct=0.6,
                                 giris_kapisi=False, start=0, end=len(close))
    assert net1[0] == pytest.approx((105.0 / 99.0 - 1.0) * 100.0 - 0.6,
                                    abs=1e-6)
    # Geniş hedef kuralı: 3×0,6=1,8 altı hedef kabul edilmez.
    assert mod.simule_uzun_tutma(close, atr, atr_pct, 1.0, 1.5, 1.5,
                                 min_hold_bars=1, cost_pct=0.6,
                                 giris_kapisi=False, start=0,
                                 end=len(close)) == []
    assert mod.giris_hedef_min(1.8, 0.6) is True
    assert mod.giris_hedef_min(1.7, 0.6) is False


def test_trend_giris_kosulu():
    mod = _modul()
    # Uzun düşüş sonrası kısa SMA uzun SMA'yı yukarı keser ve fiyat üstte.
    close = np.concatenate([np.linspace(120.0, 100.0, 30),
                            np.linspace(101.0, 115.0, 20)])
    sinyal = mod.trend_sinyalleri(close, 3, 10)
    assert sinyal.dtype == bool
    assert sinyal.sum() >= 1
    # Kesit yoksa (tek yönlü düz seri) sinyal yok.
    duz = np.full(50, 100.0)
    assert mod.trend_sinyalleri(duz, 3, 10).sum() == 0
    # Fiyat uzun SMA altındayken kesiş olsa bile giriş yok.
    alt = np.concatenate([np.linspace(100.0, 120.0, 20),
                          np.linspace(119.0, 95.0, 30)])
    s_alt = mod.trend_sinyalleri(alt, 3, 10)
    for i in range(10, len(alt)):
        if s_alt[i]:
            assert alt[i] > np.mean(alt[i - 9:i + 1])


def test_dsr_pbo_hesabina_bag():
    mod = _modul()
    pcts = [2.0, -1.0, 1.5, -0.5, 0.8, -1.2, 2.2, -0.7, 1.1, -0.3,
            0.9, -1.4, 1.8, -0.6, 0.4, 1.3]
    d = mod.dsr_hesapla(pcts, 12)
    beklenen, neden = mod.edge_senkron.deflated_sharpe(pcts, 12)
    assert d["dsr"] == beklenen
    assert d["neden"] == neden
    assert d["deneme_sayisi"] == 12
    assert d["esik"] == mod.edge_senkron.DSR_MIN
    # Tek deneme → DSR None (eşik düşürülmez, neden kalır).
    assert mod.dsr_hesapla(pcts, 1)["dsr"] is None
    matris = {
        "k1": [2.0, -1.0, 1.5, -0.5, 0.8, -1.2, 2.2, -0.7, 1.1, -0.3],
        "k2": [0.5, -0.8, 0.4, -0.9, 0.2, -1.1, 0.3, -0.5, 0.1, -0.2],
        "k3": [-0.4, 0.9, -0.2, 1.1, -0.6, 0.7, -0.3, 0.8, -0.5, 0.6],
    }
    p = mod.pbo_hesapla(matris)
    beklenen_pbo, _, neden_pbo = mod.edge_senkron.cscv_pbo(matris)
    assert p["pbo"] == beklenen_pbo
    assert p["neden"] == neden_pbo
    assert p["esik"] == mod.edge_senkron.PBO_MAX
    # Tek konfig → PBO None + neden.
    assert mod.pbo_hesapla({"k1": matris["k1"]})["pbo"] is None
    # Farklı uzunluklar ortak min'e kırpılır.
    p2 = mod.pbo_hesapla({"k1": matris["k1"], "k2": matris["k2"][:7]})
    assert p2["detay"]["kirpma"]["ortak_islem"] == 7


def test_olasilik_ve_sabit_veri_tekrarlanabilir():
    mod = _modul()
    rng = np.random.default_rng(7)
    close = 100.0 * np.cumprod(1.0 + rng.normal(0, 0.004, 400))
    atr = close * 0.005
    atr_pct = atr / close * 100.0
    p1 = mod.olasilik_serisi(close, 0, 250)
    p2 = mod.olasilik_serisi(close, 0, 250)
    assert np.array_equal(p1, p2)
    assert np.all((p1 > 0) & (p1 < 1))
    a = mod.simule_olasilik(close, atr, atr_pct, p1, 0.55, 1.8, 1.5, 24,
                            cost_pct=0.6, giris_kapisi=False,
                            start=250, end=len(close))
    b = mod.simule_olasilik(close, atr, atr_pct, p1, 0.55, 1.8, 1.5, 24,
                            cost_pct=0.6, giris_kapisi=False,
                            start=250, end=len(close))
    assert a == b
    assert mod.ozet_detay(a, 0.6) == mod.ozet_detay(b, 0.6)
    # Hedef 1,8 altı (1,5) işlem üretmez (geniş hedef + komisyon kapısı).
    assert mod.simule_olasilik(close, atr, atr_pct, p1, 0.55, 1.5, 1.5, 24,
                               cost_pct=0.6, giris_kapisi=False,
                               start=250, end=len(close)) == []


def test_maker_hesabi_ve_eski_davranis():
    mod = _modul()
    cfg = {"risk": {"commission_pct": 0.0015, "maker_commission_pct": 0.0010,
                    "spread_pct": 0.0010, "slippage_pct": 0.0010}}
    u = mod.ucret_puani(cfg)
    assert u["maker_puan"] == pytest.approx(0.40)
    assert u["taker_puan"] == pytest.approx(0.60)
    assert u["maker_puan"] < u["taker_puan"]
    # maker=0 → eski davranış (maker = taker komisyonu).
    cfg0 = {"risk": {"commission_pct": 0.0015, "maker_commission_pct": 0,
                     "spread_pct": 0.0010, "slippage_pct": 0.0010}}
    u0 = mod.ucret_puani(cfg0)
    assert u0["maker_komisyon_puan"] == pytest.approx(0.15)
    assert u0["maker_puan"] == pytest.approx(0.50)
