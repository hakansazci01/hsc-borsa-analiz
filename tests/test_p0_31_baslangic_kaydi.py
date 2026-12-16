"""P0-31 — baslangic kaydi ve panel performans gosterimi."""
from __future__ import annotations

import json
import time
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui import net_hesabi as nh
from ui import panel_gerceklik as pg

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "olasilik_motor_state.json"


def _backup():
    return STATE.read_text(encoding="utf-8")


def _restore(txt):
    STATE.write_text(txt, encoding="utf-8")


def test_ilk_acilista_yazilir():
    backup = _backup()
    try:
        d = json.loads(backup)
        d.pop("baslangic_kasa", None)
        d.pop("baslangic_tarih", None)
        STATE.write_text(json.dumps(d), encoding="utf-8")
        v = pg.baslangic_kasa_kaydet(12345.0)
        assert v == 12345.0
        assert pg.baslangic_kasa_oku() == 12345.0
        d2 = json.loads(STATE.read_text(encoding="utf-8"))
        assert d2["baslangic_kasa"] == 12345.0
        assert "baslangic_tarih" in d2
    finally:
        _restore(backup)


def test_ikinci_acilista_degismez():
    backup = _backup()
    try:
        d = json.loads(backup)
        d["baslangic_kasa"] = 999.0
        STATE.write_text(json.dumps(d), encoding="utf-8")
        v = pg.baslangic_kasa_kaydet(5555.0)
        assert v == 999.0
        assert pg.baslangic_kasa_oku() == 999.0
    finally:
        _restore(backup)


def test_portfoy_getirisi_hesabi():
    assert nh.net_pct(10000, 11000) == 10.0


def test_kumulatif_net_ve_sayi_panelde():
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
    alltext = []
    for attr in ("markdown", "caption", "warning", "error", "info"):
        for w in getattr(a, attr, []):
            alltext.append(str(w.value) if hasattr(w, "value") else str(w))
    joined = "\n".join(alltext)
    assert "Kapalı işlem neti (kümülatif)" in joined
    # sayi gorunur
    assert str(pg.kapali_islem_sayisi()) in joined or "kapalı işlem" in joined


def test_baslangic_yoksa_eksi():
    backup = _backup()
    try:
        d = json.loads(backup)
        d.pop("baslangic_kasa", None)
        d.pop("baslangic_tarih", None)
        STATE.write_text(json.dumps(d), encoding="utf-8")
        # portfoy getirisi None -> panel "—"
        a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
        a.run()
        alltext = []
        for attr in ("markdown", "caption", "warning", "error", "info"):
            for w in getattr(a, attr, []):
                alltext.append(str(w.value) if hasattr(w, "value") else str(w))
        joined = "\n".join(alltext)
        assert "Portföy getirisi: —" in joined
    finally:
        _restore(backup)
