"""Portföy risk sınırı: pozisyon sayısı, aynı sembol, nominal, bozuk config."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import portfoy_riski as pr  # noqa: E402


def _ayar(**kw):
    return {**pr.VARSAYILAN, "gecerli": True, **kw}


def test_sinir_alti_serbest():
    r = pr.kontrol([], yeni_sembol="BTC_TRY", yeni_nominal=100, kasa=1000,
                   ayar=_ayar())
    assert r["ok"] is True and r["acik"] == 1 and r["kalan_pct"] > 0


def test_pozisyon_sayisi_siniri():
    poz = [{"symbol": f"S{i}", "notional": 10} for i in range(3)]
    r = pr.kontrol(poz, yeni_sembol="X", yeni_nominal=10, kasa=1000, ayar=_ayar())
    assert r["ok"] is False and "azami acik pozisyon" in r["reason"]


def test_ayni_sembol_siniri():
    poz = [{"symbol": "BTC_TRY", "notional": 10}]
    r = pr.kontrol(poz, yeni_sembol="BTC_TRY", yeni_nominal=10, kasa=1000,
                   ayar=_ayar())
    assert r["ok"] is False and "ayni sembol" in r["reason"]


def test_toplam_nominal_siniri():
    poz = [{"symbol": "A", "notional": 350}]
    r = pr.kontrol(poz, yeni_sembol="B", yeni_nominal=100, kasa=1000, ayar=_ayar())
    assert r["ok"] is False and "toplam nominal" in r["reason"]


def test_nominal_qty_carp_entry():
    poz = {"A": {"symbol": "A", "qty": 2, "entry": 100}}
    r = pr.kontrol(poz, yeni_sembol="B", yeni_nominal=100, kasa=1000,
                   ayar=_ayar(max_total_position_pct=0.25))
    assert r["ok"] is False  # 200 + 100 = %30 > %25


def test_config_eksik_varsayilan_bozuk_fail_closed(tmp_path):
    a = pr.ayarlar({})
    assert a["gecerli"] is True and a["max_open_positions"] == 3
    bozuk = pr.ayarlar({"risk": {"max_open_positions": "abc"}})
    assert bozuk["gecerli"] is False
    r = pr.kontrol([], yeni_sembol="X", yeni_nominal=1, kasa=100, ayar=bozuk)
    assert r["ok"] is False and "risk_ayari_bozuk" in r["reason"]
    p = tmp_path / "c.yaml"
    p.write_text("risk:\n  max_total_position_pct: 2.0\n", encoding="utf-8")
    assert pr.ayarlar(config_path=p)["gecerli"] is False


def test_kontrol_pozisyonlari_degistirmez():
    poz = [{"symbol": "A", "notional": 10}]
    kopya = [dict(x) for x in poz]
    pr.kontrol(poz, yeni_sembol="A", yeni_nominal=10, kasa=1000, ayar=_ayar())
    assert poz == kopya
