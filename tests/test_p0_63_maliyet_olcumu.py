"""P0-63 — maliyet/hedge/maker dolum ölçüm çekirdeği testleri (ağ yok)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
_SRC = ROOT / "scripts" / "p0_63_maliyet_olcumu.py"


def _modul():
    spec = importlib.util.spec_from_file_location("p063_olcum", _SRC)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _dizi(close, high=None, low=None):
    close = np.asarray(close, dtype=float)
    high = close.copy() if high is None else np.asarray(high, dtype=float)
    low = close.copy() if low is None else np.asarray(low, dtype=float)
    atr = np.full(len(close), 1.0)
    atr_pct = atr / np.where(close > 0, close, np.nan) * 100.0
    return close, high, low, atr, atr_pct


def test_maker_dolum_senaryosu():
    mod = _modul()
    # Ref 100, hedef %1.8 -> giriş limiti 98.2.
    # Bar 2: close 97.0 (tetikler) ama Low 98.5 → limit 98.2'ye değmedi.
    # Bar 3: Low 98.0 → gerçekçi dolum (98.2); bar 4: High 100.2 >= 99.9676 → hedef.
    close = [100.0, 100.0, 97.0, 100.0, 100.2]
    high = [100.0, 100.0, 97.5, 100.1, 100.2]
    low = [100.0, 100.0, 98.5, 98.0, 99.8]
    c, h, l, atr, atr_pct = _dizi(close, high, low)
    kw = dict(cost_pct=0.5, taker_cost_pct=0.6, atr_mult=1.2)
    g_net, _ = mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.8,
                          fill="maker_gercekci", start=0, end=len(c), **kw)
    y_net, _ = mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.8,
                          fill="maker_100", start=0, end=len(c), **kw)
    assert len(g_net) == 1
    assert g_net[0] == pytest.approx(1.8 - 0.5, abs=1e-6)
    assert len(y_net) == 1
    # 100% dolumda bar 2'de (close 97 <= 98.2) giriş sayılır, bar 3'te hedef.
    assert y_net[0] == pytest.approx(1.8 - 0.5, abs=1e-6)


def test_maker_dolmayan_emir_islem_sayilmaz():
    mod = _modul()
    # Limit 98.2'ye hiçbir mum değmiyor → gerçekçi dolumda işlem yok.
    close = [100.0, 100.0, 99.0, 99.5, 100.0, 100.5]
    high = [100.0, 100.0, 99.5, 100.0, 100.5, 101.0]
    low = [100.0, 100.0, 98.8, 99.0, 99.8, 100.0]
    c, h, l, atr, atr_pct = _dizi(close, high, low)
    kw = dict(cost_pct=0.5, taker_cost_pct=0.6, atr_mult=1.2,
              start=0, end=len(c))
    net, _ = mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.8,
                        fill="maker_gercekci", **kw)
    assert net == []


def test_ucret_nete_yansir():
    mod = _modul()
    close = [100.0, 100.0, 97.0, 100.0, 97.5]
    c, h, l, atr, atr_pct = _dizi(close)
    kw = dict(fill="taker", atr_mult=1.0, start=0, end=len(c))
    a, ua = mod.simule(c, h, l, atr, atr_pct, hedef_pct=2.0,
                       cost_pct=0.2, **kw)
    b, ub = mod.simule(c, h, l, atr, atr_pct, hedef_pct=2.0,
                       cost_pct=0.6, **kw)
    assert len(a) == len(b) > 0
    for x, y in zip(a, b):
        assert x - y == pytest.approx(0.4)
    for y in ub:
        assert y == pytest.approx(0.6)
    oa, ob = mod.ozet_uyumlu(a, ua), mod.ozet_uyumlu(b, ub)
    assert oa["net_toplam_puan"] - ob["net_toplam_puan"] == pytest.approx(
        0.4 * len(a))
    assert ob["ucret_toplam_puan"] == pytest.approx(0.6 * len(b))


def test_hedef_esigi_alti_islem_sayilmaz():
    mod = _modul()
    # Sıkı kapı: 8 × 2 × 0.15 = 2.4 puan; 1.8 altındaki ve 2.4 altı elenir.
    hedefler = (1.5, 1.8, 2.0, 2.5, 3.0)
    assert mod.kombinasyonlar(hedefler, rr_k=8.0,
                              taraf_komisyon_puani=0.15)
    secili = {h for _, h in mod.kombinasyonlar(hedefler, rr_k=8.0,
                                               taraf_komisyon_puani=0.15)}
    assert secili == {2.5, 3.0}
    c, h, l, atr, atr_pct = _dizi([100.0, 100.0, 97.0, 100.0])
    kw = dict(cost_pct=0.6, atr_mult=1.0, fill="taker",
              taraf_komisyon_puani=0.15, rr_k=8.0, start=0, end=len(c))
    assert mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.8, **kw)[0] == []
    assert mod.simule(c, h, l, atr, atr_pct, hedef_pct=2.5,
                      **kw)[0] != []
    assert mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.5,
                      min_hedef_pct=1.8, cost_pct=0.6, atr_mult=1.0,
                      start=0, end=len(c))[0] == []


def test_fee_model_maliyet_okuma():
    mod = _modul()
    u = mod.ucret_bilgisi({"risk": {"commission_pct": 0.0015,
                                    "spread_pct": 0.0010,
                                    "slippage_pct": 0.0010,
                                    "tax_pct": 0.0, "financing_pct": 0.0}})
    assert u["taker_puan"] == pytest.approx(0.60)
    # P0-69: varsayılan maker komisyon 0.10% → tur = 2*0.10 + 2*0.10 = 0.40
    assert u["maker_puan"] == pytest.approx(0.40)
    assert u["komisyon_puani"] == pytest.approx(0.15)
    assert u["valid"] == 1.0


def test_sabit_veri_tekrarlanabilir():
    mod = _modul()
    close = [100.0, 100.0, 98.0, 99.5, 100.5, 98.5, 99.0, 101.5, 100.0]
    c, h, l, atr, atr_pct = _dizi(close)
    kw = dict(cost_pct=0.5, taker_cost_pct=0.6, atr_mult=1.2,
              fill="maker_gercekci", start=0, end=len(c))
    a = mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.8, **kw)
    b = mod.simule(c, h, l, atr, atr_pct, hedef_pct=1.8, **kw)
    assert a == b
    assert mod.ozet_uyumlu(*a) == mod.ozet_uyumlu(*b)
