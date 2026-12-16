"""P0-36 — TL bakiye egrisi ve kapanis farki."""
from __future__ import annotations

import json
from pathlib import Path

from ui import equity_egrisi as eq
from ui import panel_gerceklik as pg

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"


def test_tl_alani_yoksa_seri_yok():
    sat = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    sat = [r for r in sat if r.get("side") == "SAT"]
    assert eq.tl_seri(sat, 0.0) is None


def test_tl_seri_dogru_toplaniyor():
    islemler = [
        {"ts": 1, "net_tl": 100},
        {"ts": 2, "net_tl": -30},
        {"ts": 3, "net_tl": 50},
    ]
    s = eq.tl_seri(islemler, 1000)
    assert s == [(1, 1100.0), (2, 1070.0), (3, 1120.0)]


def test_tl_var_mi():
    assert eq.tl_var_mi([{"ts": 1, "net_tl": 5}]) is True
    assert eq.tl_var_mi([{"ts": 1, "net_pct": 5}]) is False


def test_kapanis_sayisi_ledger_ile_tutarli():
    sat = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    sat = [r for r in sat if r.get("side") == "SAT"]
    # Sabit 218 bayatlıyordu: panel sayısı defterle AYNI olmalı, geçmiş küçülmez.
    assert pg.kapali_islem_sayisi() == len(sat)
    assert len(sat) >= 218


def test_dort_eksik_satir_yakalanir():
    islemler = [{"ts": 1, "net_pct": 1.0}, {"net_pct": 2.0},
                {"net_pct": 3.0}, {"net_pct": 4.0}, {"net_pct": 5.0}]
    eq.seri(islemler, 0)
    assert eq.atlanan_sayisi() == 4


def test_panel_render_olur():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
