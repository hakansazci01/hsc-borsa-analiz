"""BIST tarama çekirdeği testleri (ağ yok; fetcher enjekte edilir)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ui import bist_tarama as bt


def _df(yukselen=True, n=120):
    fiyat = np.linspace(100, 140 if yukselen else 80, n)
    return pd.DataFrame({
        "Open": fiyat - 1,
        "High": fiyat + 1,
        "Low": fiyat - 2,
        "Close": fiyat,
        "Volume": np.full(n, 1000.0),
    })


def test_metrikler_yetersiz_veri():
    assert bt.metrikler(None) is None
    assert bt.metrikler(pd.DataFrame()) is None
    assert bt.metrikler(_df(n=30)) is None


def test_metrikler_temel_alanlar():
    m = bt.metrikler(_df())
    assert m is not None
    assert m["fiyat"] > 0
    assert m["sma20"] > 0
    assert m["getiri20_pct"] > 0
    assert m["rsi14"] is not None


def test_skor_yukselen_daha_iyi():
    yuk = bt.skorla(bt.metrikler(_df(yukselen=True)))
    düş = bt.skorla(bt.metrikler(_df(yukselen=False)))
    assert yuk > düş


def test_tara_siralama_ve_hatalar():
    sahte = {
        "AAA": _df(yukselen=True),
        "BBB": _df(yukselen=False),
        "CCC": pd.DataFrame(),  # yetersiz
    }

    def getir(s):
        return sahte[s]

    sonuc = bt.tara(["aaa", "BBB", "CCC"], veri_getir=getir)
    assert sonuc["ok"] is True
    assert sonuc["istenen"] == 3
    assert sonuc["okunan"] == 2
    assert [a["sembol"] for a in sonuc["adaylar"]] == ["AAA", "BBB"]
    assert sonuc["hatalar"]["CCC"] == "yetersiz_veri"
    assert sonuc["live_allowed"] is False


def test_tara_istisna_yakalar():
    def getir(s):
        if s == "BOZUK":
            raise RuntimeError("ağ yok")
        return _df()

    sonuc = bt.tara(["BOZUK", "AAA"], veri_getir=getir)
    assert sonuc["hatalar"]["BOZUK"] == "RuntimeError"
    assert sonuc["okunan"] == 1


def test_tara_tekil():
    çağrı = []

    def getir(s):
        çağrı.append(s)
        return _df()

    bt.tara(["AAA", "aaa", " AAA "], veri_getir=getir)
    assert çağrı == ["AAA"]


def test_tara_zaman_asimi_atlar():
    """Takılan sembol taramayı kilitlemez; 'zaman_asimi' ile işaretlenir."""
    import time as _t

    def yavas(s):
        _t.sleep(1.5)
        return _df()

    t0 = _t.monotonic()
    sonuc = bt.tara(["AAA", "BBB"], veri_getir=yavas, workers=2,
                    sembol_zaman_asimi=0.2)
    gecen = _t.monotonic() - t0
    assert gecen < 1.2
    assert sonuc["hatalar"]["AAA"] == "zaman_asimi"
    assert sonuc["hatalar"]["BBB"] == "zaman_asimi"
    assert sonuc["okunan"] == 0


def test_tara_paralel_ayni_sonuc():
    sahte = {"AAA": _df(yukselen=True), "BBB": _df(yukselen=False),
             "CCC": pd.DataFrame()}

    def getir(s):
        return sahte[s]

    tek = bt.tara(["AAA", "BBB", "CCC"], veri_getir=getir, workers=1)
    çok = bt.tara(["AAA", "BBB", "CCC"], veri_getir=getir, workers=8)
    anahtar = lambda a: (a["sembol"], a["skor"])  # noqa: E731
    assert [anahtar(a) for a in tek["adaylar"]] == [anahtar(a) for a in çok["adaylar"]]
    assert tek["hatalar"] == çok["hatalar"]


def test_endeks_sembolleri_enjekte():
    assert bt.endeks_sembolleri(
        kaynak=["thyao", " GARAN ", ""]) == ["THYAO", "GARAN"]


def test_endeks_sembolleri_hatada_bos(monkeypatch):
    import sys
    import types

    mod = types.ModuleType("borsapy")

    class Index:
        def __init__(self, sembol):
            raise RuntimeError("ağ yok")

    mod.Index = Index
    monkeypatch.setitem(sys.modules, "borsapy", mod)
    assert bt.endeks_sembolleri() == []
