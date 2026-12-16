"""P0-58 — tek işlem boyut kapısı: risk, nominal, stop geometrisi, config."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import islem_boyut_kapisi as ibk  # noqa: E402


def test_normal_boyut_gecer():
    r = ibk.kontrol(qty=1, fiyat=100, stop=98, kasa=1000)
    assert r["ok"] is True and r["reason"] == "ok"
    assert r["nominal_pct"] == 0.1          # %10 nominal
    assert r["risk_pct"] == 0.002           # %0,2 risk


def test_nominal_asilirsa_red():
    # 3×100 = %30 nominal > %25; risk 3×1 = %0,3 (risk sınırı altında)
    r = ibk.kontrol(qty=3, fiyat=100, stop=99, kasa=1000)
    assert r["ok"] is False
    assert r["reason"] == "azami_nominal_asildi"


def test_risk_asilirsa_red():
    # 2,4×100 = %24 nominal (sınır altı) ama 2,4×10 = %2,4 risk > %2
    r = ibk.kontrol(qty=2.4, fiyat=100, stop=90, kasa=1000)
    assert r["ok"] is False
    assert r["reason"] == "azami_islem_zarari_asildi"


def test_stop_yoksa_red():
    assert ibk.kontrol(qty=1, fiyat=100, stop=0, kasa=1000)["reason"] == "stop_bilinmiyor"
    assert ibk.kontrol(qty=1, fiyat=100, stop=None, kasa=1000)["ok"] is False
    assert ibk.kontrol(qty=1, fiyat=100, stop=float("nan"), kasa=1000)["ok"] is False


def test_stop_geometrisi_gecersiz():
    for stop in (100, 101):
        r = ibk.kontrol(qty=1, fiyat=100, stop=stop, kasa=1000)
        assert r["ok"] is False and r["reason"] == "stop_geometrisi_gecersiz"


def test_dar_stop_red():
    r = ibk.kontrol(qty=1, fiyat=100, stop=99.99, kasa=1000)
    assert r["ok"] is False and r["reason"] == "stop_mesafesi_cok_dar"


def test_sayisal_olmayan_ve_sifir_kasa_red():
    assert ibk.kontrol(qty="x", fiyat=100, stop=99, kasa=1000)["reason"] == "sayisal_degil"
    assert ibk.kontrol(qty=1, fiyat=100, stop=99, kasa=0)["reason"] == "pozitif_olmali"
    assert ibk.kontrol(qty=float("inf"), fiyat=100, stop=99, kasa=1000)["ok"] is False


def test_config_okuma_ve_bozuk_ayar_guvenli_varsayilan():
    assert ibk.ayarlar() == {"max_trade_loss_pct": 0.02,
                             "max_trade_notional_pct": 0.25,
                             "min_stop_pct": 0.001}
    bozuk = ibk.ayarlar(settings={"risk": {"max_trade_loss_pct": "abc",
                                          "max_trade_notional_pct": 2,
                                          "min_stop_pct": 0}})
    assert bozuk == ibk.VARSAYILAN
