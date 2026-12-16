"""Ortam ön kontrolü: Python, disk, saat sapması ve ölçülemedi durumu."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import ortam_kontrolu as ok  # noqa: E402


def test_python_surumu():
    assert ok.python_kontrol((3, 10, 0))["ok"] is True
    assert ok.python_kontrol((3, 12, 1))["ok"] is True
    eski = ok.python_kontrol((3, 8, 0))
    assert eski["ok"] is False and "eski" in eski["mesaj"]


def test_disk_esigi(monkeypatch):
    class K:
        total, used, free = 100, 90, 10

    monkeypatch.setattr(ok.shutil, "disk_usage", lambda p: K())
    assert ok.disk_kontrol(esik=0.05)["ok"] is True   # %10 >= %5

    class K2:
        total, used, free = 100, 98, 2

    monkeypatch.setattr(ok.shutil, "disk_usage", lambda p: K2())
    r = ok.disk_kontrol(esik=0.05)
    assert r["ok"] is False and "Disk alanı az" in r["mesaj"]


def test_saat_sapmasi_esik():
    alt = ok.saat_kontrol(lambda: 1000.0, lambda: 1010.0, esik=30)
    assert alt["ok"] is True and alt["deger"] == 10.0
    ust = ok.saat_kontrol(lambda: 1000.0, lambda: 1100.0, esik=30)
    assert ust["ok"] is False and "Saat sapması" in ust["mesaj"]


def test_zaman_kaynagi_yoksa_olculemedi():
    r = ok.saat_kontrol(None)
    assert r["ok"] is False and r["olculemedi"] is True
    assert "ölçülemedi" in r["mesaj"].lower()
    assert len(ok.kontrol(None)["kritik"]) == 1  # saat kritik olarak işaretlenir


def test_kontrol_ozeti():
    r = ok.kontrol(lambda: 1000.0, surum=(3, 12, 0))
    assert set(r) == {"ok", "kartlar", "kritik"}
    assert [k["ad"] for k in r["kartlar"]] == ["python", "disk", "saat"]


def test_panel_apptest_ortam_karti():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Ortam ön kontrolü" in str(x.value) for x in a.subheader)
