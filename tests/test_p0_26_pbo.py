"""P0-26 — PBO düzeltmesi (işlem getirileri), sayfalı uzun geçmiş, yayın kuralı.

Ağ YOK: borsapy sahte istemciyle taklit edilir.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ui import parametre_kaynagi as pk

ROOT = Path(__file__).resolve().parent.parent
_SRC = ROOT / "scripts" / "ilk_parametre_yayinla.py"


def _modul():
    spec = importlib.util.spec_from_file_location("ilk_yayin", _SRC)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _kaynak(monkeypatch, tmp_path):
    monkeypatch.setattr(pk, "DOSYA", tmp_path / "aktif_parametreler.json")
    return tmp_path


# --------------------------------------------------------------- PBO (işlem)
def test_pbo_islem_getirisiyle_ve_elle_dogrulanmis():
    """A her zaman B'den iyi → her IS seçimi OOS'ta da doğru → PBO = 0.0."""
    mod = _modul()
    matris = {
        "atr=1.2,grid=1.0": [1.0] * 16,
        "atr=1.8,grid=2.0": [-1.0] * 16,
    }
    pbo, detay, neden = mod._pbo_islemsel(matris)

    assert neden is None
    assert pbo == pytest.approx(0.0, abs=1e-12)
    assert detay["konfig_sayisi"] == 2
    assert detay["kirpma"]["ortak_islem"] == 16


def test_pbo_ters_siralama_sifirdan_buyuk():
    """B her zaman A'dan iyi → aday hep B → PBO = 0.0 (tutarlı)."""
    mod = _modul()
    pbo, _, neden = mod._pbo_islemsel({"A": [-1.0] * 16, "B": [1.0] * 16})
    assert neden is None and pbo == pytest.approx(0.0, abs=1e-12)


def test_pbo_farkli_islem_sayilari_kirpilir():
    mod = _modul()
    pbo, detay, neden = mod._pbo_islemsel({
        "A": [0.5] * 10, "B": [0.2] * 12, "C": [0.9] * 6,
    })
    assert detay["kirpma"]["ortak_islem"] == 6
    assert detay["kirpma"]["konfig_islem"] == {"A": 10, "B": 12, "C": 6}
    assert neden is None and pbo is not None


def test_pbo_islemsiz_konfignull():
    mod = _modul()
    pbo, detay, neden = mod._pbo_islemsel({"A": [1.0] * 8, "B": []})
    assert pbo is None and "kapalı işlemi yok" in neden
    assert detay["konfig_sayisi"] == 2


def test_pbo_kucuk_seride_hesaplanmaz():
    mod = _modul()
    pbo, detay, neden = mod._pbo_islemsel({"A": [1.0, -1.0], "B": [0.5, -0.5]})
    assert pbo is None and isinstance(neden, str)


# -------------------------------------------------------------- sayfalama
def _sahte_borsapy(monkeypatch, *, bos_pencere: int = 0) -> list[tuple[str, str]]:
    cagrilar: list[tuple[str, str]] = []
    pencere_basi = datetime(2026, 6, 1)

    class _Crypto:
        def __init__(self, symbol: str):
            self.symbol = symbol

        def history(self, *, start=None, end=None, interval="1h", **_k):
            cagrilar.append((start, end))
            if len(cagrilar) <= bos_pencere:
                return pd.DataFrame()
            bas = pd.Timestamp(start)
            # 14 günlük pencere, saatlik 336 mum (tekrar eden kenarlar dahil)
            idx = pd.date_range(bas, periods=336, freq="1h")
            return pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0,
                                 "Close": 100.5, "Volume": 1.0}, index=idx)

    modul = types.SimpleNamespace(Crypto=_Crypto)
    monkeypatch.setitem(sys.modules, "borsapy", modul)
    return cagrilar


def test_uzun_gecmis_sayfalanir(monkeypatch):
    mod = _modul()
    cagrilar = _sahte_borsapy(monkeypatch)

    frame = mod._uzun_gecmis("BTC_TRY", "5m", 1200, now=datetime(2026, 9, 1))

    assert frame is not None and len(frame) == 1200
    assert frame.index.is_monotonic_increasing
    assert not frame.index.has_duplicates
    assert len(cagrilar) >= 2                      # gerçekten parça parça


def test_uzun_gecmis_bos_saglayici(monkeypatch):
    mod = _modul()
    _sahte_borsapy(monkeypatch, bos_pencere=99)
    assert mod._uzun_gecmis("BTC_TRY", "1h", 500) is None


def test_kosum_veri_yoksa_durur(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "_uzun_gecmis", lambda *a, **k: None)
    sonuc = mod.kosum()
    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_yok"
    assert mod.main(["--all"]) == 1
    assert not pk.DOSYA.exists()


# ------------------------------------------------- çoklu koşum yayın kuralı
GECEN = {"islem_sayisi": 120, "dsr": 0.97, "pbo": 0.05, "oos_expectancy": 0.4,
         "egitim_dogrulama_ayri": True}
GECMEYEN = {"islem_sayisi": 18, "dsr": 0.001, "pbo": 0.7, "oos_expectancy": None,
            "egitim_dogrulama_ayri": True}


def _sonuc(symbol: str, interval: str, dogrulama: dict) -> dict:
    return {"ok": True, "symbol": symbol, "interval": interval, "mum": 12000,
            "folds": [{"train": [0, 10], "test": [11, 20], "secim": "x",
                       "test_islem": 3, "test_ort_pct": 0.1}],
            "secimler": ["x"], "atr_mult": 1.5, "grid_step_pct": 1.0,
            "dogrulama": dict(dogrulama,
                              veri_araligi=["2026-01-01", "2026-12-01"]),
            "notlar": {}}


def _kosum_taklidi(monkeypatch, gecen: set[tuple[str, str]]):
    mod = _modul()

    def sahte(*, limit=0, interval="1h", symbol="BTC_TRY", **k):
        return _sonuc(symbol, interval,
                      GECEN if (symbol, interval) in gecen else GECMEYEN)

    monkeypatch.setattr(mod, "kosum", sahte)
    return mod


def test_hicbir_kosum_gecmezse_yayin_yok(monkeypatch):
    mod = _kosum_taklidi(monkeypatch, set())
    assert mod.main(["--all"]) == 1
    assert not pk.DOSYA.exists()


def test_tek_kosum_gecerse_yayin(monkeypatch):
    mod = _kosum_taklidi(monkeypatch, {("ETH_TRY", "1h")})
    assert mod.main(["--all"]) == 0
    durum = pk.oku()
    assert durum["ok"] is True and durum["surum"] == 1
    assert durum["kosum_id"] == "p0_26:ETH_TRY:1h"


def test_birden_fazla_kosum_gecerse_yayin_yok(monkeypatch):
    mod = _kosum_taklidi(monkeypatch, {("BTC_TRY", "1h"), ("ETH_TRY", "1h")})
    assert mod.main(["--all"]) == 1
    assert not pk.DOSYA.exists()


def test_yayin_sonrasi_canli_karar_dosyadan_okur(monkeypatch):
    from ui import market_regime

    mod = _kosum_taklidi(monkeypatch, {("BTC_TRY", "5m")})
    with pytest.raises(pk.ParametreKaynagiYok):
        market_regime.atr_mult()
    assert mod.main(["--all"]) == 0
    assert market_regime.atr_mult() == 1.5
    assert market_regime.grid_step() == pytest.approx(0.01)
