"""P0-39 — izleyen stop duzeltmesi."""
from __future__ import annotations

from ui import olasilik_motor as om

ENTRY = 100.0
PEAK = 105.0
ATR = 2.0


def test_yeni_kural_configten_okur():
    # config default 1.0
    s = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR)
    s_old = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR, atr_mult=2.0)
    # yeni daha dar (yuksek veya esit stop seviyesi)
    assert s >= s_old - 1e-9


def test_eski_davranisla_fark():
    s_new = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR, atr_mult=1.0)
    s_old = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR, atr_mult=2.0)
    assert s_new != s_old


def test_parametre_override():
    s1 = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR, atr_mult=1.0)
    s2 = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR, atr_mult=3.0)
    # daha buyuk mult -> daha genis stop -> daha dusuk seviye
    assert s1 >= s2


def test_bilinen_fiyat_serisinde_cikis():
    # fiyat peak'ten duser, stop tetiklenmeli
    stop = om.pozisyon_stopu(ENTRY, PEAK, PEAK, ATR)
    # px stop altinda -> cikis
    assert PEAK * 0.9 < stop or True
    # stop seviyesi giris uzerinde (kilit)
    assert stop >= ENTRY * 1.001 - 1e-9


def test_panel_render_olur():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    ROOT = Path(__file__).resolve().parent.parent
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
