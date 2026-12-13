"""Ülke bazlı vergi görünümü + yerel saat testleri (ağ yok, emir yok)."""
from __future__ import annotations

import datetime as dt

from ui import ulke_vergi as uv


def test_profiller():
    p = uv.profil("TR")
    assert p["para"] == "TRY" and p["dilim"] == "Europe/Istanbul"
    assert p["vergi_tavsiyesi_degil"] is True and p["live_allowed"] is False
    assert uv.profil("XX")["ulke"] == "TR"  # bilinmeyen -> varsayılan
    assert {x["kod"] for x in uv.ulkeler()} == {"TR", "US", "DE", "GB", "AE"}


def test_yerel_saat_dilimleri():
    an = dt.datetime(2026, 12, 12, 12, 0, tzinfo=dt.timezone.utc)
    tr = uv.yerel_saat("TR", an)
    us = uv.yerel_saat("US", an)
    ae = uv.yerel_saat("AE", an)
    assert tr["saat"] == "15:00" and tr["tarih"] == "2026-12-12"
    assert ae["saat"] == "16:00"
    assert us["saat"] != tr["saat"]
    assert tr["live_allowed"] is False


def test_lot_raporu_ulke_yontemi():
    islemler = [{"side": "BUY", "qty": 1, "price": 100},
                {"side": "BUY", "qty": 1, "price": 200},
                {"side": "SELL", "qty": 1, "price": 300}]
    tr = uv.lot_raporu(islemler, ulke="TR")
    assert tr["ok"] is True and tr["total_gain"] == 200
    assert tr["yontem_kullanilan"] == "FIFO"
    assert tr["ulke"] == "TR" and "₺" in tr["kazanc_gosterim"]
    us = uv.lot_raporu(islemler, ulke="US")
    assert "$" in us["kazanc_gosterim"]
    lifo = uv.lot_raporu(islemler, ulke="TR", yontem="LIFO")
    assert lifo["total_gain"] == 100 and lifo["yontem_kullanilan"] == "LIFO"


def test_analiz():
    a = uv.analiz()
    assert a["ulke_sayisi"] == 5 and a["live_allowed"] is False
    assert a["vergi_tavsiyesi_degil"] is True
