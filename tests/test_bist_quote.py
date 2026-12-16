"""BIST kotasyon ucu: gerçek veri kaynağı borsapy; testler ağsız sahteler."""
from __future__ import annotations

import sys
import types

import pandas as pd
from fastapi.testclient import TestClient

from backend.app.main import _bist_cache, app


def _sahte_borsapy(frame):
    mod = types.ModuleType("borsapy")

    class Ticker:
        def __init__(self, symbol):
            self.symbol = symbol

        def history(self, period="5d", interval="1d"):
            return frame

    mod.Ticker = Ticker
    return mod


def _cerceve():
    idx = pd.date_range("2026-12-10", periods=2, tz="Europe/Istanbul")
    return pd.DataFrame(
        {
            "Open": [100.0, 110.0],
            "High": [105.0, 120.0],
            "Low": [99.0, 108.0],
            "Close": [104.0, 118.8],
            "Volume": [1000.0, 2000.0],
        },
        index=idx,
    )


def test_bist_kotasyon_gercek_semadan_doner(monkeypatch):
    _bist_cache.clear()
    monkeypatch.setitem(sys.modules, "borsapy", _sahte_borsapy(_cerceve()))
    with TestClient(app) as c:
        r = c.get("/bist/quote/THYAO")
    assert r.status_code == 200
    veri = r.json()
    assert veri["ok"] is True
    assert veri["symbol"] == "THYAO"
    assert veri["last"] == 118.8
    assert veri["changePct"] == 14.23
    assert veri["source"] == "borsapy"
    assert veri["verdict"] == "NO-GO"
    assert veri["live_allowed"] is False


def test_bist_kotasyon_gecersiz_sembol(monkeypatch):
    monkeypatch.setitem(sys.modules, "borsapy", _sahte_borsapy(_cerceve()))
    with TestClient(app) as c:
        r = c.get("/bist/quote/ab-cd")
    veri = r.json()
    assert veri["ok"] is False
    assert veri["error"] == "gecersiz_sembol"


def test_bist_kotasyon_bos_veri(monkeypatch):
    _bist_cache.clear()
    monkeypatch.setitem(sys.modules, "borsapy", _sahte_borsapy(pd.DataFrame()))
    with TestClient(app) as c:
        r = c.get("/bist/quote/THYAO")
    veri = r.json()
    assert veri["ok"] is False
    assert veri["error"] == "veri_yok"


def test_bist_kotasyon_uzakta_kimlik_ister(monkeypatch):
    monkeypatch.setitem(sys.modules, "borsapy", _sahte_borsapy(_cerceve()))
    with TestClient(app) as c:
        r = c.get("/bist/quote/THYAO", headers={"X-Forwarded-For": "1.2.3.4"})
    assert r.status_code == 401
