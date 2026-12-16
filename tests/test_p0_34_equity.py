"""P0-34 — equity egrisi ve islem isaretleri."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import equity_egrisi as eq

ROOT = Path(__file__).resolve().parent.parent


def test_seri_sirali_ve_toplam():
    islemler = [{"ts": 2, "net": -50}, {"ts": 1, "net": 100}]
    s = eq.seri(islemler, 10000)
    assert s == [(1.0, 10100.0), (2.0, 10050.0)]


def test_bos_liste_bos_seri():
    assert eq.seri([], 10000) == []


def test_zaman_olmayan_atlanir_ve_sayi():
    islemler = [{"ts": 1, "net": 10}, {"net": 5}, {"net": 7}]
    s = eq.seri(islemler, 1000)
    assert len(s) == 1
    assert eq.atlanan_sayisi() == 2


def test_panel_render_olur():
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
    # grafik nesnesi olusur
    g = eq.grafik_olustur(100000.0)
    assert g is not None


def test_veri_yoksa_mesaj():
    # grafik_olustur None donerse panel mesaj gosterir; fonksiyon seviyesinde test
    assert eq.grafik_olustur(100000.0, kok=ROOT / "nonexistent_dir_xyz") is None
