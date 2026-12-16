"""Grafik çizim yardımcıları testleri (ağ yok)."""
from __future__ import annotations

import pytest

from ui import chart_drawings as cd


def test_fib_seviyeleri():
    s = cd.fib_seviyeleri(100.0, 200.0)
    assert len(s) == len(cd.FIB_ORANLARI)
    assert s[0]["fiyat"] == 100.0
    assert s[-1]["fiyat"] == 200.0
    yari = next(x for x in s if x["oran"] == 0.5)
    assert yari["fiyat"] == 150.0


def test_fib_gecersiz_fiyat():
    with pytest.raises(ValueError):
        cd.fib_seviyeleri(0, 100)
    with pytest.raises(ValueError):
        cd.fib_seviyeleri(100, -5)


def test_seviye_ekle_siralar():
    s = cd.seviye_ekle([], 150.0, "direnç")
    s = cd.seviye_ekle(s, 100.0, "destek")
    s = cd.seviye_ekle(s, 120.0)
    assert [x["fiyat"] for x in s] == [100.0, 120.0, 150.0]
    assert s[0]["etiket"] == "destek"


def test_seviye_ekle_gecersiz():
    with pytest.raises(ValueError):
        cd.seviye_ekle([], 0)


def test_seviye_sil():
    s = [{"fiyat": 1.0, "etiket": ""}, {"fiyat": 2.0, "etiket": ""}]
    assert cd.seviye_sil(s, 0) == [{"fiyat": 2.0, "etiket": ""}]
    assert cd.seviye_sil(s, 99) == s
    assert len(s) == 2  # girdi değişmez


def test_trend_gecerli():
    assert cd.trend_gecerli("2026-01-01", 100, "2026-02-01", 120)
    assert not cd.trend_gecerli("2026-01-01", 100, "2026-01-01", 100)
    assert not cd.trend_gecerli("2026-01-01", 0, "2026-02-01", 120)
    assert not cd.trend_gecerli("a", "x", "b", "y")
