"""P0-25 — ilk parametre yayını (doğrulama koşumu → yayın) testleri.

Gerçek ağ YOK: klines taklit edilir; yayın yolu ve kapı GERÇEK koddur
(`ui.parametre_kaynagi`). Durum dosyası sandbox'tadır.
"""

from __future__ import annotations

import importlib.util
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


GECEN = {
    "islem_sayisi": 120, "dsr": 0.97, "pbo": 0.05, "oos_expectancy": 0.4,
    "egitim_dogrulama_ayri": True,
}
GECMEYEN = {
    "islem_sayisi": 18, "dsr": 0.0013, "pbo": 0.115, "oos_expectancy": None,
    "egitim_dogrulama_ayri": True,
}


def _sahte_sonuc(dogrulama=None, atr=1.5, step=1.0) -> dict:
    return {"ok": True, "symbol": "BTC_TRY", "interval": "1h", "mum": 3000,
            "folds": [{"train": [0, 10], "test": [11, 20],
                       "secim": "atr=1.5,grid=1.0", "test_islem": 3,
                       "test_ort_pct": 0.1}],
            "secimler": ["atr=1.5,grid=1.0"],
            "atr_mult": atr, "grid_step_pct": step,
            "dogrulama": dict(dogrulama if dogrulama is not None else GECEN,
                              veri_araligi=["2026-01-01", "2026-02-01"]),
            "notlar": {}}


@pytest.fixture(autouse=True)
def _kaynak(monkeypatch, tmp_path):
    yol = tmp_path / "aktif_parametreler.json"
    monkeypatch.setattr(pk, "DOSYA", yol)
    return yol


def _mtf(n: int = 3000) -> pd.DataFrame:
    """Gerçekçi olmayan ama deterministik mum serisi (test verisi)."""
    t = np.arange(n)
    fiyat = 100.0 + 6.0 * np.sin(t / 12.0) + 0.004 * t
    return pd.DataFrame({"Open": fiyat, "High": fiyat * 1.004,
                         "Low": fiyat * 0.996, "Close": fiyat})


# ------------------------------------------------------- ölçüm (gerçek yol)
def test_kosum_gercek_metrikleri_uretir(monkeypatch):
    mod = _modul()
    # P0-26: veri artık sayfalı `_uzun_gecmis` üzerinden gelir.
    monkeypatch.setattr(mod, "_uzun_gecmis", lambda *a, **k: _mtf())

    sonuc = mod.kosum(limit=3000, interval="1h")

    assert sonuc["ok"] is True
    assert sonuc["mum"] == 3000 and len(sonuc["folds"]) == 4
    d = sonuc["dogrulama"]
    assert d["egitim_dogrulama_ayri"] is True
    assert isinstance(d["islem_sayisi"], int) and d["islem_sayisi"] >= 0
    assert d["deneme_sayisi"] == 12
    assert sonuc["atr_mult"] in mod.ATR_GRID
    assert sonuc["grid_step_pct"] in mod.STEP_GRID


def test_veri_yoksa_kosum_durur(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "_uzun_gecmis", lambda *a, **k: None)

    sonuc = mod.kosum()
    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_yok"
    assert mod.main([]) == 2
    assert not pk.DOSYA.exists()


# ----------------------------------------------- kapıyı geçen koşum yayınlar
def test_kapiyi_gecen_kosum_yayinlar(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "kosum", lambda **k: _sahte_sonuc())

    assert mod.main([]) == 0
    durum = pk.oku()
    assert durum["ok"] is True and durum["surum"] == 1
    assert durum["degerler"] == {"atr_mult": 1.5, "grid_step_pct": 1.0}


def test_yeniden_kosum_surumu_artirir(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "kosum", lambda **k: _sahte_sonuc())

    assert mod.main([]) == 0
    assert mod.main([]) == 0
    assert pk.oku()["surum"] == 2
    assert pk.oku()["surum_sayisi"] == 2


def test_dry_yayinlamaz(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "kosum", lambda **k: _sahte_sonuc())

    assert mod.main(["--dry"]) == 0
    assert not pk.DOSYA.exists()


# -------------------------------------------- kapıyı geçmeyen koşum yazmaz
def test_kapiyi_gecmeyen_kosum_yayinlamaz(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "kosum",
                        lambda **k: _sahte_sonuc(dogrulama=GECMEYEN))

    assert mod.main([]) == 1
    assert not pk.DOSYA.exists()
    assert pk.oku()["reason_code"] == "kaynak_yok"


# ------------------------------------------- karar yolu gerçekten dosyayı okur
def test_karar_yolu_yayinlanan_degeri_kullanir(monkeypatch):
    from ui import market_regime

    mod = _modul()
    monkeypatch.setattr(mod, "kosum",
                        lambda **k: _sahte_sonuc(atr=1.8, step=1.5))

    with pytest.raises(pk.ParametreKaynagiYok):     # yayın öncesi: fail-closed
        market_regime.atr_mult()

    assert mod.main([]) == 0
    assert market_regime.atr_mult() == 1.8
    assert market_regime.grid_step() == pytest.approx(0.015)


def test_yayin_dogrulama_metrigini_saklar(monkeypatch):
    mod = _modul()
    monkeypatch.setattr(mod, "kosum", lambda **k: _sahte_sonuc())

    assert mod.main([]) == 0
    durum = pk.oku()
    assert durum["dogrulama"]["dsr"] == 0.97
    assert durum["kosum_id"] == "p0_26:BTC_TRY:1h"
    assert pk.status()["kapi_gecti"] is True
