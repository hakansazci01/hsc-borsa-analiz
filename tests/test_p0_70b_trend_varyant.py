"""P0-70b trend varyantları: maliyet seçimi, uzun ufuk min-hold, karar eşiği."""
from __future__ import annotations

import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import p0_70_trend_dogrulama as p70  # noqa: E402
from scripts import p0_70b_trend_varyant as p70b  # noqa: E402


def test_maliyet_bilinmeyen_taker():
    assert p70b.maliyet("maker") == 0.40
    assert p70b.maliyet("taker") == 0.60
    assert p70b.maliyet("") == 0.60          # fail-safe
    assert p70b.maliyet("bilinmeyen") == 0.60


def test_uzun_ufuk_min_hold_oncesi_cikmaz():
    close = np.array([100, 100, 100, 90, 95, 98, 97, 90], dtype=float)
    atr = np.ones(len(close))
    sinyal = np.zeros(len(close), dtype=bool)
    sinyal[1] = True
    netler = p70b.simule_trend_uzun(
        close, atr, sinyal, 1.0, min_hold=5, cost_pct=0.0, start=0, end=len(close))
    # min_hold olmasa i=3'te 90'dan çıkardı; 5 bar dolunca 97'den çıkar.
    assert netler == [-3.0]


def test_karar_esikleri():
    assert p70.karar(0.96, 0.05)["dogrulandi"] is True
    assert p70.karar(0.94, 0.05)["dogrulandi"] is False
    assert p70.karar(0.96, 0.11)["dogrulandi"] is False
    assert p70.karar(None, 0.05)["dogrulandi"] is False


def test_ucret_payi():
    assert p70b.ucret_payi({"ucret_toplam_puan": 1.0,
                            "net_toplam_puan": 3.0}) == 0.25
    assert p70b.ucret_payi({"ucret_toplam_puan": 0,
                            "net_toplam_puan": 0}) is None
    assert p70b.ucret_payi({}) is None
