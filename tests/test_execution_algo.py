"""İcra algoritmaları (TWAP/iceberg) — yalnızca plan, emir YOK."""

from __future__ import annotations

import pytest

from ui import execution_algo as ea
from ui import order_rehearsal as orr


def test_twap_dilimleri_toplami_ve_zamanlamasi():
    p = ea.twap_plan(1000.0, slices=5, duration_min=50.0, price=100.0,
                     min_notional=10.0)
    assert p["ok"] is True and p["algo"] == "twap"
    assert p["slice_count"] == 5
    assert p["interval_min"] == pytest.approx(10.0)
    assert sum(x["notional_try"] for x in p["slices"]) == pytest.approx(
        p["total_notional_try"], abs=1e-6)
    assert p["total_notional_try"] == pytest.approx(1000.0, abs=1e-6)
    assert p["slices"][0]["at_min"] == 0.0
    assert p["slices"][-1]["at_min"] > p["slices"][0]["at_min"]
    assert all(x["notional_try"] >= 10.0 for x in p["slices"])
    assert p["sent"] is False and p["live_allowed"] is False
    assert p["verdict"] == "NO-GO"


def test_twap_dilim_sayisi_notionale_gore_kucultur():
    p = ea.twap_plan(95.0, slices=20, duration_min=30.0, price=100.0,
                     min_notional=10.0)
    assert p["ok"] is True
    assert p["slice_count"] == 9  # 95 // 10
    assert all(x["notional_try"] >= 10.0 for x in p["slices"])


def test_twap_gecersiz_ve_minnotional_alti():
    for args in ({"notional_try": 0, "slices": 5, "duration_min": 10, "price": 100},
                 {"notional_try": 100, "slices": 0, "duration_min": 10, "price": 100},
                 {"notional_try": 100, "slices": 5, "duration_min": 0, "price": 100},
                 {"notional_try": 100, "slices": 5, "duration_min": 10, "price": 0}):
        assert ea.twap_plan(**args)["ok"] is False
    kucuk = ea.twap_plan(5.0, slices=5, duration_min=10, price=100,
                         min_notional=10.0)
    assert kucuk["ok"] is False and kucuk["reason"] == "minNotional_alti"


def test_twap_step_yuvarlama():
    p = ea.twap_plan(100.0, slices=3, duration_min=30, price=50000.0,
                     min_notional=10.0, step=0.00001)
    assert p["ok"] is True
    for x in p["slices"]:
        assert x["qty"] == pytest.approx(round(x["qty"] / 0.00001) * 0.00001,
                                         abs=1e-12)


def test_twap_toplam_miktar_kaybi_yok():
    """Regresyon: son dilimde kayan nokta floor'u 1 adım kaybettirmemeli."""
    fiyat = 2575340.0
    adim = 0.00001
    toplam = 9 * adim  # yürütülebilir toplam
    p = ea.twap_plan(toplam * fiyat, slices=5, duration_min=30.0, price=fiyat,
                     min_notional=10.0, step=adim)
    assert p["ok"] is True
    assert sum(x["qty"] for x in p["slices"]) == pytest.approx(toplam, abs=1e-12)
    assert p["slice_count"] == 5


def test_iceberg_gorunen_dilim():
    p = ea.iceberg_plan(100.0, visible_try=25.0, price=100.0, min_notional=10.0)
    assert p["ok"] is True and p["algo"] == "iceberg"
    assert p["slice_count"] == 4
    assert p["slices"][0]["notional_try"] == pytest.approx(25.0)
    assert p["total_notional_try"] == pytest.approx(100.0, abs=1e-6)
    assert p["sent"] is False and p["live_allowed"] is False


def test_plan_dagitici():
    assert ea.plan("twap", 100, price=100)["algo"] == "twap"
    assert ea.plan("iceberg", 100, price=100)["algo"] == "iceberg"
    kotu = ea.plan("twapx", 100, price=100)
    assert kotu["ok"] is False and "bilinmeyen_algo" in kotu["reason"]


def test_prova_icra_planini_icerir_ve_gondermez():
    p = orr.rehearse("BTC_TRY", "BUY", 100.0, algo="twap",
                     price_getter=lambda s: 100000.0,
                     filters_getter=lambda s: {"min_qty": 0.000001,
                                               "step": 0.000001,
                                               "tick": 0.01,
                                               "min_notional": 10.0},
                     balance_getter=lambda: 265.0)
    plan = p.get("execution_plan")
    assert plan["algo"] == "twap" and plan["ok"] is True
    assert p["sent"] is False and p["live_allowed"] is False
    # ALGO 1'de bile her dilim minNotional ustunde
    assert all(x["notional_try"] >= 10.0 for x in plan["slices"])


def test_prova_iceberg_planini_icerir():
    p = orr.rehearse("BTC_TRY", "BUY", 100.0, algo="iceberg",
                     price_getter=lambda s: 2_500_000.0,
                     filters_getter=lambda s: {"min_qty": 0.000001,
                                               "step": 0.00001,
                                               "tick": 1.0,
                                               "min_notional": 10.0},
                     balance_getter=lambda: 265.0)
    plan = p.get("execution_plan")
    assert plan["algo"] == "iceberg" and plan["ok"] is True
    assert plan["slice_count"] >= 2
    assert sum(x["qty"] for x in plan["slices"]) == pytest.approx(
        4e-05, abs=1e-12)  # 100 TRY / 2,5M, step 1e-05


def test_prova_bilinmeyen_algo_neden_ekler():
    p = orr.rehearse("BTC_TRY", "BUY", 100.0, algo="yok",
                     price_getter=lambda s: 100000.0,
                     filters_getter=lambda s: {"min_qty": 0.000001,
                                               "step": 0.000001,
                                               "tick": 0.01,
                                               "min_notional": 10.0},
                     balance_getter=lambda: 265.0)
    assert any("icra planı" in n for n in p["nedenler"])
    assert p["sent"] is False
