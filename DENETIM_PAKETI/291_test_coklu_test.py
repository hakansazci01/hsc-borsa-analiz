# -*- coding: utf-8 -*-
"""::DEV — 303 coin taramasında çoklu test/FDR düzeltmesi."""
from __future__ import annotations

from pathlib import Path

from ui import coklu_test as ct


def test_bh_kurali():
    rows = [
        {"sembol": "A", "p_value": 0.0001},
        {"sembol": "B", "p_value": 0.02},
        {"sembol": "C", "p_value": 0.04},
        {"sembol": "D", "p_value": 0.60},
    ]
    r = ct.bh_filtre(rows, q=0.10)
    # m=4: eşikler .025/.05/.075/.10 → A,B,C geçer, D reddedilir.
    assert r["gecen"] == ["A", "B", "C"]
    assert r["reddedilen"] == ["D"]
    assert r["m"] == 4


def test_yuksek_p_degerleri_gecer():
    rows = [{"sembol": "X", "p_value": 0.8}, {"sembol": "Y", "p_value": 0.9}]
    r = ct.bh_filtre(rows)
    assert r["gecen"] == [] and r["esik"] == 0.0


def test_bos_liste():
    r = ct.bh_filtre([])
    assert r["ok"] is True and r["gecen"] == []


def test_baglanti():
    root = Path(__file__).resolve().parent.parent
    fa = (root / "ui" / "firsat_avcilari.py").read_text(encoding="utf-8")
    se = (root / "ui" / "statistiksel_edge.py").read_text(encoding="utf-8")
    assert "coklu_test as _ct" in fa and "bh_filtre(" in fa
    assert "holdout" in se and "p_value" in se
