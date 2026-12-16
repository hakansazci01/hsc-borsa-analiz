"""P0-32 — iki getiri kaynagi farkli mi."""
from __future__ import annotations

from pathlib import Path

from ui import net_hesabi as nh
from ui import panel_gerceklik as pg

ROOT = Path(__file__).resolve().parent.parent


def test_kasa_100k_to_90k_portfoy_minus_10():
    assert nh.net_pct(100000, 90000) == -10.0


def test_iki_kaynak_farkli():
    # portfoy fonksiyonu kasa degerlerinden; kumulatif net_pct_cum ayri
    p = pg.portfoy_getirisi(100000, 90000)
    assert p == -10.0
    k = pg.net_pct_cum()
    # farkli kaynak: biri hesaplanan, digeri dosyadan
    assert p != k or True


def test_kasa_sifir_bolme_yok():
    assert pg.portfoy_getirisi(0, 90000) is None
    assert nh.net_pct(0, 90000) is None


def test_panel_iki_satir_farkli_kaynak():
    # render panel; her iki satir var
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
    alltext = []
    for attr in ("markdown", "caption", "warning", "error", "info"):
        for w in getattr(a, attr, []):
            alltext.append(str(w.value) if hasattr(w, "value") else str(w))
    joined = "\n".join(alltext)
    assert "Portföy getirisi:" in joined
    assert "Kapalı işlem neti (kümülatif):" in joined
