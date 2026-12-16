"""3.1 — Güvenli yeniden başlatma izleme modu."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import izleme_modu as im  # noqa: E402


def test_varsayilan_config_15_ve_sifir_kapali():
    assert im.dakika_oku({"risk": {}}) == 15
    assert im.dakika_oku({}) == 15
    assert im.dakika_oku({"risk": {"resume_observe_minutes": 0}}) == 0
    assert im.dakika_oku({"risk": {"resume_observe_minutes": "abc"}}) == 15
    assert im.dakika_oku() == 15


def test_ilk_n_dakika_giris_yok():
    for dk in (1, 5, 14, 15):
        d = im.durum(1000.0, 1000.0 + dk * 60 - 1, dakika=15)
        assert d["aktif"] is True and d["kalan_sn"] > 0
        assert im.giris_izinli(1000.0, 1000.0 + dk * 60 - 1, dakika=15) is False


def test_sure_sonunda_normal():
    d = im.durum(1000.0, 1000.0 + 15 * 60, dakika=15)
    assert d["aktif"] is False and d["kalan_dk"] == 0
    assert im.giris_izinli(1000.0, 1000.0 + 15 * 60, dakika=15) is True


def test_kapali_ayar_giris_serbest():
    assert im.durum(1000.0, 1005.0, dakika=0)["aktif"] is False
    assert im.giris_izinli(1000.0, 1005.0, config={"risk": {"resume_observe_minutes": 0}}) is True


def test_cikis_stop_her_zaman_serbest_ve_metin():
    assert im.cikis_serbest(1000.0, 1001.0) is True
    assert im.panel_metni(im.durum(1000.0, 1000.0, dakika=15)) == "İzleme modu: 15 dk kaldı"
    assert "kapalı" in im.panel_metni(im.durum(1000.0, 2000.0, dakika=15))


def test_panel_apptest():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("İzleme modu" in str(x.value) for x in a.subheader)
