"""Piyasa yapıcı simülasyonu testleri (ağ yok, emir yok)."""
from __future__ import annotations

import math

from ui import market_maker as mm


def _salinen(n=120, taban=100.0, genlik=2.0):
    c = [taban + genlik * math.sin(i / 4.0) for i in range(n)]
    h = [x + 0.5 for x in c]
    l = [x - 0.5 for x in c]
    return c, h, l


def test_salinen_piyasada_dolum_ve_maliyet():
    c, h, l = _salinen()
    r = mm.simulate(c, h, l, 506.0, spread_pct=0.10, commission_pct=0.001)
    assert r["ok"] is True and r["fills"] > 0
    assert r["cost"] > 0
    assert r["net"] == round(r["gross"] - r["cost"], 4)
    assert r["live_allowed"] is False and r["go"] is False


def test_envanter_tavani_asilmaz():
    c, h, l = _salinen()
    r = mm.simulate(c, h, l, 506.0, max_envanter_pct=20.0)
    assert r["ok"] is True
    assert r["max_envanter_try"] <= r["envanter_tavani_try"] + 1e-6


def test_komisyon_neti_dusurur():
    c, h, l = _salinen()
    a = mm.simulate(c, h, l, 506.0, commission_pct=0.0)
    b = mm.simulate(c, h, l, 506.0, commission_pct=0.002)
    assert a["net"] >= b["net"]


def test_gecersiz_girdi_fail_closed():
    kisa = mm.simulate([1.0] * 5, [1.0] * 5, [1.0] * 5, 506.0)
    assert kisa["ok"] is False and kisa["live_allowed"] is False
    assert mm.simulate([], [], [], 506.0)["ok"] is False
    assert mm.simulate([1] * 30, [1] * 30, [1] * 30, 0)["ok"] is False
    assert mm.simulate([1] * 30, [1] * 30, [1] * 30, 506.0,
                       spread_pct=0)["ok"] is False


def test_analiz():
    a = mm.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False

def test_envanter_kaydirma_ve_trend_filtresi():
    # Düşen seri: trend filtresi yeni alımı kapatır -> dolum artmaz.
    dusen = [200.0 - i for i in range(150)]
    h = [x + 0.5 for x in dusen]
    l = [x - 0.5 for x in dusen]
    a = mm.simulate(dusen, h, l, 506.0)
    b = mm.simulate(dusen, h, l, 506.0, trend_sma=50)
    assert a["ok"] and b["ok"]
    assert b["fills"] <= a["fills"]

    # Envanter kaydırma parametresi geçerli sonuç üretir (varsayılan davranış korunur).
    c, hh, ll = _salinen()
    varsayilan = mm.simulate(c, hh, ll, 506.0)
    kaydirilmis = mm.simulate(c, hh, ll, 506.0, envanter_kaydirma=1.0)
    assert varsayilan["ok"] and kaydirilmis["ok"]
    assert kaydirilmis["live_allowed"] is False
