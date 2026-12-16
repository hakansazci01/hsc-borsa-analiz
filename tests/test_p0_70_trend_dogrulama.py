"""P0-70 — trend doğrulama: fold geometrisi, DSR/PBO formülü, eşik mantığı."""
from __future__ import annotations

import math
import pathlib
import statistics
import sys
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import p0_70_trend_dogrulama as p70  # noqa: E402
from ui import edge_senkron  # noqa: E402


def test_foldlar_8_ve_cakismaz():
    folds = p70.foldlari(6000)
    assert len(folds) == 8
    for tr_s, tr_e, te_s, te_e in folds:
        assert 0 <= tr_s < tr_e <= te_s < te_e <= 6000
    for a, b in zip(folds, folds[1:]):
        assert a[3] <= b[2]  # OOS dilimleri çakışmaz


def test_karar_esik_mantigi():
    assert p70.karar(0.96, 0.05)["dogrulandi"] is True
    assert p70.karar(0.95, 0.10)["dogrulandi"] is True   # sınırlar dahil
    assert p70.karar(0.94, 0.05)["dogrulandi"] is False
    assert p70.karar(0.96, 0.11)["dogrulandi"] is False
    assert p70.karar(None, 0.05)["dogrulandi"] is False
    assert p70.karar(0.96, None)["dogrulandi"] is False


def test_dsr_formulu_bagimsiz_hesapla():
    """edge_senkron DSR'si ile belgelenmiş formülün elle hesabı aynı olmalı."""
    pcts = [0.5, -0.2, 0.8, 0.1, -0.4, 0.6, 0.3, -0.1, 0.2, 0.05]
    n = 5
    deger, neden = edge_senkron.deflated_sharpe(pcts, n)
    t = len(pcts)
    sr = statistics.fmean(pcts) / statistics.stdev(pcts)
    ort = statistics.fmean(pcts)
    m2 = sum((x - ort) ** 2 for x in pcts) / t
    m3 = sum((x - ort) ** 3 for x in pcts) / t
    m4 = sum((x - ort) ** 4 for x in pcts) / t
    y3, y4 = m3 / m2 ** 1.5, m4 / (m2 * m2)
    g = edge_senkron.EULER_GAMMA
    z = NormalDist().inv_cdf
    sr0 = math.sqrt(1.0 / (t - 1)) * (
        (1.0 - g) * z(1.0 - 1.0 / n) + g * z(1.0 - 1.0 / (n * math.e)))
    beklenen = NormalDist().cdf(
        (sr - sr0) * math.sqrt(t - 1)
        / math.sqrt(1.0 - y3 * sr + (y4 - 1.0) / 4.0 * sr * sr))
    assert neden is None
    assert deger == pytest.approx(beklenen, abs=1e-12)


def test_pbo_sentetik_tek_konfig_ustun():
    matris = {"A": [1.0] * 8, "B": [-1.0] * 8}
    pbo, detay, neden = edge_senkron.cscv_pbo(matris)
    assert neden is None and pbo == 0.0
    assert detay["konfig_sayisi"] == 2


def test_kosum_yapisi_sentetik_birim():
    """Birim testi: sentetik seride 8 fold ve rapor alanları üretilir (sonuç iddiası değil)."""
    rng = np.random.default_rng(7)
    n = 1200
    close = np.maximum(100 + np.cumsum(rng.normal(0, 1, n)), 1.0)
    df = pd.DataFrame({"Open": close, "High": close + 1, "Low": close - 1,
                       "Close": close, "Volume": 1.0})
    s = p70.kosum(df, cost_pct=0.60)
    assert s["fold_sayisi"] == 8 and len(s["tablo"]) == 8
    assert {"dsr", "pbo", "karar", "ozet", "secilenler"} <= set(s)
    assert all({"fold", "oos_islem", "oos_net_ort"} <= set(r) for r in s["tablo"])
