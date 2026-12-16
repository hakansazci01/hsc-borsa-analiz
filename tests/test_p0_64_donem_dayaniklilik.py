"""P0-64 dönem dayanıklılığı: dilimler, özet ve izleyen stop katkısı."""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import p0_64_donem_dayaniklilik as p64  # noqa: E402
from scripts import p0_69_strateji_ailesi as p69  # noqa: E402


def _df(n: int = 300) -> pd.DataFrame:
    close = np.linspace(100, 110, n)
    return pd.DataFrame({"Open": close, "High": close + 1, "Low": close - 1,
                         "Close": close, "Volume": 1.0})


def test_dilimler_uc_ve_tam_kapsar():
    d = p64.dilimler(_df(300))
    assert list(d) == ["erken", "orta", "son"]
    assert [len(v) for v in d.values()] == [100, 100, 100]
    assert len(pd.concat(d.values())) == 300


def test_satir_alanlari():
    r = p64._satir("BTCTRY", "erken", "izleyen_stop", [1.0, -0.5])
    assert r["islem"] == 2 and r["pf"] is not None
    assert r["sembol"] == "BTCTRY" and r["dilim"] == "erken"


def test_izleyen_stop_sabit_stoptan_iyi():
    close = np.array([100, 100, 120, 105, 95, 95], dtype=float)
    atr = np.ones(len(close))
    sinyal = np.zeros(len(close), dtype=bool)
    sinyal[1] = True
    sabit = p64.simule_sabit_stop(close, atr, sinyal, 1.0, cost_pct=0.0)
    izleyen = p69.simule_trend(close, atr, sinyal, 1.0, cost_pct=0.0)
    assert sum(sabit) < sum(izleyen)


def test_kosum_alti_satir_uretir():
    rows = p64.kosum(_df(1200), "BTCTRY")
    assert len(rows) == 6  # 3 dilim × 2 tip
    assert {r["tip"] for r in rows} == {"izleyen_stop", "sabit_ilk_stop"}
