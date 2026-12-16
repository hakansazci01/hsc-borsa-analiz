"""P0-33 — panel paper motorundan tek kasa okuyor."""
from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import panel_gerceklik as pg

ROOT = Path(__file__).resolve().parent.parent
PE = ROOT / "users" / "bot_feature_test" / "paper_engine.json"


def test_panel_paper_kasayi_okuyor():
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
    alltext = []
    for attr in ("markdown", "caption", "warning", "error", "info"):
        for w in getattr(a, attr, []):
            alltext.append(str(w.value) if hasattr(w, "value") else str(w))
    joined = "\n".join(alltext)
    assert "Portföy getirisi: -1.00%" in joined


def test_kasa_degisince_getiri_degisir():
    backup = PE.read_text(encoding="utf-8")
    try:
        d = json.loads(backup)
        d["nakit"] = 90000.0
        PE.write_text(json.dumps(d), encoding="utf-8")
        val = pg.paper_portfoy_degeri("bot_feature_test")
        assert val == 90000.0 + 2000.0
        a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
        a.run()
        alltext = []
        for attr in ("markdown", "caption", "warning", "error", "info"):
            for w in getattr(a, attr, []):
                alltext.append(str(w.value) if hasattr(w, "value") else str(w))
        joined = "\n".join(alltext)
        assert "Portföy getirisi: -8.00%" in joined
    finally:
        PE.write_text(backup, encoding="utf-8")


def test_kasa_yoksa_eksi():
    assert pg.paper_engine_oku("nonexistent_user_xyz") is None
    assert pg.portfoy_getirisi(baslangic=100000.0, guncel=None, kullanici="nonexistent_user_xyz") is None


def test_tek_okuma_noktasi():
    src = (ROOT / "app_pages" / "ana_panel.py").read_text(encoding="utf-8")
    assert "paper_engine.json" not in src
    assert "portfoy_getirisi" in src


def test_eski_islem_serisi_korunuyor():
    assert pg.net_pct_cum() is not None
