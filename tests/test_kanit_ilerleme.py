"""Hedefe ilerleme barı — gerçek kanıt verisinden, şişirme yok."""

from __future__ import annotations

import pytest

from ui import kanit_ilerleme as ki
from ui import order_gate


@pytest.fixture()
def kapi_kapali(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {"go": False})


def _tam_veri():
    return {"dsr": 0.96, "pbo": 0.05, "oos_expectancy": 0.2, "trades": 40,
            "max_drawdown_pct": 5.0, "paper_go": True}


def test_tam_kanit_yuzde_yuz(kapi_kapali):
    p = ki.hesapla(_tam_veri())
    assert p["yuzde100"] == 100
    assert all(k["gecti"] for k in p["kriterler"])
    assert p["live_allowed"] is False and p["verdict"] == "NO-GO"


def test_bos_veri_sifir(kapi_kapali):
    p = ki.hesapla({})
    assert p["yuzde100"] == 0
    assert all(k["gecti"] is False for k in p["kriterler"])
    assert p["guncelleme"] is not None  # dosya var, değer okunamasa da


def test_kismi_ilerleme_ve_pbo_yonu(kapi_kapali):
    gercek = {"dsr": 0.003, "pbo": 0.5, "oos_expectancy": -0.023,
              "trades": 14, "max_drawdown_pct": None, "paper_go": False}
    p = ki.hesapla(gercek)
    k = {x["ad"].split(" ")[0]: x for x in p["kriterler"]}
    assert 0 < p["yuzde"] < 0.5
    assert k["PBO"]["yuzde"] == pytest.approx(0.2, abs=1e-3)  # 0,1 / 0,5
    assert k["İşlem"]["yuzde"] == pytest.approx(14 / 30, abs=1e-3)
    assert k["OOS"]["yuzde"] == 0.0
    assert k["Maks"]["yuzde"] == 0.0
    # DSR iyileşince bar artar (monoton)
    iyi = dict(gercek, dsr=0.3)
    assert ki.hesapla(iyi)["yuzde"] > p["yuzde"]


def test_kapi_go_ise_yuzde_yuz(monkeypatch):
    monkeypatch.setattr(order_gate, "status", lambda: {"go": True})
    p = ki.hesapla({})
    assert p["yuzde100"] == 100 and p["kapi_go"] is True


def test_canli_ilerleme_calisir():
    p = ki.ilerleme()
    assert 0.0 <= p["yuzde"] <= 1.0
    assert p["kaynak"] == "edge_verdict.json"
    assert len(p["kriterler"]) == 6
