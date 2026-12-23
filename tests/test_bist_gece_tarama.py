"""BIST gece taraması — ağ yok, emir yok, NO-GO korunur."""
from __future__ import annotations

import json
import os
import time

import numpy as np
import pandas as pd

from scripts import bist_gece_tarama as bg


def _mum(n: int = 800, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    fiyat = 100 * np.exp(np.cumsum(rng.normal(0, 0.012, n)))
    return pd.DataFrame({
        "ts": pd.date_range("2020-01-01", periods=n, freq="D"),
        "open": fiyat * 0.995, "high": fiyat * 1.01, "low": fiyat * 0.99,
        "close": fiyat, "volume": rng.integers(1000, 5000, n).astype(float),
    })


def _veri_yaz(d, sembol: str, df: pd.DataFrame, eski_saat: float = 48) -> None:
    p = d / f"{sembol}_1d_max.csv"
    df.to_csv(p, index=False)
    t = time.time() - eski_saat * 3600
    os.utime(p, (t, t))


def test_bayat_veri_gercek_kaynaktan_tazelenir(tmp_path):
    _veri_yaz(tmp_path, "THYAO", _mum(300, seed=1))
    yeni = _mum(400, seed=2)
    r = bg.tazele(tmp_path, fetch=lambda s: yeni, gecen_saat=20)
    assert r == {"yenilenen": 1, "korunan": 0}
    okunan = pd.read_csv(tmp_path / "THYAO_1d_max.csv")
    assert len(okunan) == 400


def test_kaynak_hataliysa_eski_dosya_korunur(tmp_path):
    _veri_yaz(tmp_path, "GARAN", _mum(300, seed=3))

    def patlat(s):
        raise RuntimeError("ağ yok")

    r = bg.tazele(tmp_path, fetch=patlat, gecen_saat=20)
    assert r == {"yenilenen": 0, "korunan": 1}
    assert len(pd.read_csv(tmp_path / "GARAN_1d_max.csv")) == 300


def test_taze_dosya_yeniden_cekmez(tmp_path):
    _veri_yaz(tmp_path, "AKBNK", _mum(300), eski_saat=0)
    cagri = []
    r = bg.tazele(tmp_path, fetch=lambda s: cagri.append(s), gecen_saat=20)
    assert r == {"yenilenen": 0, "korunan": 1}
    assert cagri == []


def test_olcum_no_go_ve_kosullar(tmp_path):
    for i, s in enumerate(("THYAO", "GARAN", "AKBNK")):
        _veri_yaz(tmp_path, s, _mum(900, seed=10 + i), eski_saat=0)
    r = bg.olcum(tmp_path)
    assert r["ok"] is True
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False
    assert r["evren"] == 3
    assert r["taban_oos_10bar"]["n"] > 0
    assert set(bg.KOSULLAR).issubset(r["kosullar"])


def test_veri_yoksa_guvenli_varsayilan(tmp_path):
    r = bg.olcum(tmp_path)
    assert r["ok"] is False and r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_calistir_raporu_yazar(tmp_path):
    veri = tmp_path / "veri"
    veri.mkdir()
    for i, s in enumerate(("THYAO", "GARAN", "AKBNK")):
        _veri_yaz(veri, s, _mum(900, seed=20 + i), eski_saat=0)
    rapor = tmp_path / "bist_research.json"
    r = bg.calistir(veri, rapor, fetch=lambda s: None)
    assert r["ok"] is True
    yazilan = json.loads(rapor.read_text(encoding="utf-8"))
    assert yazilan["verdict"] == "NO-GO"
    assert yazilan["tazeleme"] == {"yenilenen": 0, "korunan": 3}


def test_main_hata_firlatmaz(monkeypatch, capsys):
    def patlat(*a, **k):
        raise RuntimeError("beklenmedik")

    monkeypatch.setattr(bg, "calistir", patlat)
    assert bg.main() == 0
    assert "BIST tarama hatası" in capsys.readouterr().out
