"""P0-40 — çıkış fiyatı doğrulama."""
from __future__ import annotations

import json
from pathlib import Path

from ui import cikis_fiyati as cf

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"


def test_gercek_satir_net_hesabi():
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    sat = [r for r in rows if r.get("side") == "SAT" and "mae_pct" in r]
    assert len(sat) > 0
    r = sat[0]
    assert abs(cf.net_hesapla(r["gross_pct"], r["cost_pct"]) - r["net_pct"]) < 1e-6


def test_mae_her_turda_guncelleniyor():
    # min mantığı
    assert cf.mae_guncelle(0.0, -2.0) == -2.0
    assert cf.mae_guncelle(-2.0, -1.0) == -2.0
    assert cf.mae_guncelle(-2.0, -3.0) == -3.0


def test_cikis_fiyati_bayat_degil():
    # güncel price kullanılır, last değil
    assert cf.cikis_fiyati_guncel(105.0, 100.0) == 105.0


def test_maliyet_tek_kez():
    assert cf.maliyet_tek_kez(5.0, 0.6, zaten_dusuldu=True) == 5.0
    assert cf.maliyet_tek_kez(5.0, 0.6, zaten_dusuldu=False) == 4.4


def test_satir_dogrula():
    row = {"gross_pct": -1.0, "net_pct": -1.6, "cost_pct": 0.6, "mae_pct": -1.0}
    ok, _ = cf.satir_dogrula(row)
    assert ok
    bad = {"gross_pct": -1.0, "net_pct": -1.0, "cost_pct": 0.6, "mae_pct": -1.0}
    ok2, _ = cf.satir_dogrula(bad)
    assert not ok2


def test_eski_kayit_notu():
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    sat = [r for r in rows if r.get("side") == "SAT"]
    eski = sum(1 for r in sat if cf.eski_kayit_mi(r))
    assert eski > 0


def test_panel_render_olur():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "ana_panel.py"), default_timeout=120)
    a.run()
    assert len(a.exception) == 0
