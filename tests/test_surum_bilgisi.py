"""1.2 — Sürüm bilgisi kartı: alanlar, bilinmiyor, sır/ortam yok."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import surum_bilgisi as sb  # noqa: E402


def test_bilgi_alanlari_ve_bilinmiyor(tmp_path):
    b = sb.bilgi(tmp_path, simdi=100.0, baslangic=40.0)
    assert set(b) == {"uygulama_surumu", "git_commit", "exe_build_tarihi",
                      "python_surumu", "calisma_suresi_sn", "calisma_klasoru"}
    assert b["uygulama_surumu"] == "bilinmiyor"
    assert b["exe_build_tarihi"] == "bilinmiyor"
    assert b["calisma_suresi_sn"] == 60.0
    assert b["python_surumu"][0].isdigit()
    assert "\\" not in b["calisma_klasoru"] and "/" not in b["calisma_klasoru"]


def test_gercek_repo_ve_sir_yok():
    b = sb.bilgi()
    assert b["uygulama_surumu"] != "bilinmiyor"
    assert b["git_commit"] != "bilinmiyor"
    metin = repr(b).lower()
    for yasak in ("password", "secret", "token", "api_key", "environ"):
        assert yasak not in metin


def test_panel_apptest_surum_karti():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Sürüm bilgisi" in str(x.value) for x in a.subheader)
