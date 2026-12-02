# -*- coding: utf-8 -*-
"""::DEV226 — BIST gün içi maliyet modeli; yalnızca hesaplama."""
from __future__ import annotations

from ui import bist_maliyet as bm


def test_round_trip_matches_research_example():
    m = bm.gidis_donus_maliyeti()
    assert abs(m - 0.2108) < 1e-4


def test_breakeven_win_rates():
    m = bm.gidis_donus_maliyeti()
    assert abs(bm.basabas_kazanma_orani(0.3, 0.3, m) - 0.851) < 0.01
    assert abs(bm.basabas_kazanma_orani(0.6, 0.6, m) - 0.676) < 0.01
    assert bm.basabas_kazanma_orani(0, 0, m) is None


def test_profile_fail_closed():
    p = bm.profil()
    assert p["ok"] is True and p["verdict"] == "NO-GO"
    assert p["live_allowed"] is False
    assert p["gidis_donus_pct"] > 0
