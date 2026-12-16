"""B.3 — Otomatik başlatma denetimi: var/yok/ölçülemedi, salt okunur."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import otomatik_baslatma as ob  # noqa: E402


def _d(r):
    return {k["ad"]: k["durum"] for k in r["kayitlar"]}


def test_bat_var_yok(tmp_path):
    b = tmp_path / ob.BAT_ADI
    r = ob.denetle(bat=b, run_fn=lambda: None, gorev_fn=lambda: None)
    assert _d(r)["startup_bat"] == "yok" and r["uyari"]
    b.write_text("@echo off", encoding="utf-8")
    r2 = ob.denetle(bat=b, run_fn=lambda: None, gorev_fn=lambda: None)
    assert _d(r2)["startup_bat"] == "var" and r2["acik_sayisi"] == 1
    assert r2["sistem_degistirildi"] is False


def test_cift_kayit_uyarisi(tmp_path):
    b = tmp_path / ob.BAT_ADI
    b.write_text("@echo off", encoding="utf-8")
    r = ob.denetle(bat=b, run_fn=lambda: "python launch_all.py", gorev_fn=lambda: None)
    assert r["acik_sayisi"] == 2 and "çift" in r["uyari"]


def test_hatalar_olculemedi(tmp_path):
    def patlat():
        raise OSError("erişim yok")
    r = ob.denetle(bat=tmp_path / "x.bat", run_fn=patlat, gorev_fn=patlat)
    d = _d(r)
    assert d["registry_run"] == "olculemedi" and d["zamanlanmis_gorev"] == "olculemedi"
    assert r["olculemeyen_sayisi"] == 2 and r["sistem_degistirildi"] is False


def test_gercek_makine_denetimi_cokertmez():
    r = ob.denetle()
    assert r["sistem_degistirildi"] is False
    assert len(r["kayitlar"]) == 3


def test_panel_apptest_baslatma_karti():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Otomatik başlatma" in str(x.value) for x in a.subheader)
