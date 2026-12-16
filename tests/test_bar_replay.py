"""Bar replay çekirdeği testleri (ağ yok)."""
from __future__ import annotations

import pandas as pd

from ui import bar_replay as br


def _df(n=10):
    return pd.DataFrame(
        {"Close": [float(i) for i in range(1, n + 1)],
         "Open": [float(i) for i in range(1, n + 1)]},
    )


def test_pencere_konum_dahil():
    p = br.pencere(_df(), 3)
    assert len(p) == 4
    assert p["Close"].iloc[-1] == 4.0


def test_pencere_kirpar():
    df = _df()
    assert len(br.pencere(df, 999)) == len(df)
    assert len(br.pencere(df, -5)) == 1


def test_pencere_bos_veri():
    assert br.pencere(None, 3).empty
    assert br.pencere(pd.DataFrame(), 0).empty


def test_son_konum():
    assert br.son_konum(_df()) == 9
    assert br.son_konum(None) == 0


def test_adim_sinirlar():
    assert br.adim(0, -1, 9) == 0
    assert br.adim(9, 1, 9) == 9
    assert br.adim(4, 1, 9) == 5


def test_sma():
    s = pd.Series([1.0, 2.0, 3.0, 4.0])
    assert br.sma(s, 2) == 3.5
    assert br.sma(s, 5) is None


def test_rsi():
    yukselen = pd.Series([float(i) for i in range(1, 20)])
    assert br.rsi(yukselen) == 100.0
    sabit = pd.Series([5.0] * 20)
    assert br.rsi(sabit) == 50.0
    assert br.rsi(pd.Series([1.0, 2.0])) is None
    deger = br.rsi(pd.Series(
        [44.0, 44.3, 44.1, 43.6, 44.4, 45.1, 45.0, 45.6, 46.4, 46.2,
         45.8, 46.8, 47.1, 47.0, 47.8]))
    assert deger is not None and 60 < deger <= 100
