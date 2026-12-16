"""BIST veri beslemesi: borsapy gerçek kaynak testleri (ağ yok)."""
from __future__ import annotations

import sys
import types

import pandas as pd
import pytest

from backend.app.services.data_feeds import TEFASFeed


def _sahte_borsapy(frame):
    mod = types.ModuleType("borsapy")

    class Ticker:
        def __init__(self, symbol):
            self.symbol = symbol

        def history(self, period="5d", interval="1d"):
            return frame

    mod.Ticker = Ticker
    return mod


@pytest.mark.asyncio
async def test_bist_fiyati_borsapy_ile(monkeypatch):
    frame = pd.DataFrame({
        "Open": [330.0], "High": [335.0], "Low": [328.0],
        "Close": [332.75], "Volume": [34793109.0],
    })
    monkeypatch.setitem(sys.modules, "borsapy", _sahte_borsapy(frame))
    besleme = TEFASFeed(["THYAO"], interval_sec=1)
    tick = await besleme.fetch_symbol("THYAO")
    assert tick is not None
    assert tick.symbol == "THYAO"
    assert tick.close == 332.75
    assert tick.source == "borsapy"


@pytest.mark.asyncio
async def test_bist_borsapy_bos_ise_None(monkeypatch):
    monkeypatch.setitem(sys.modules, "borsapy", _sahte_borsapy(pd.DataFrame()))
    besleme = TEFASFeed(["ESKI"], interval_sec=1)
    # TEFAS eşlemesi olmayan sembol: hiçbir kaynak veri vermez -> None
    tick = await besleme.fetch_symbol("ESKI")
    assert tick is None


@pytest.mark.asyncio
async def test_bist_borsapy_istisna_yakalanir(monkeypatch):
    mod = types.ModuleType("borsapy")

    class Ticker:
        def __init__(self, symbol):
            raise RuntimeError("ağ yok")

    mod.Ticker = Ticker
    monkeypatch.setitem(sys.modules, "borsapy", mod)
    besleme = TEFASFeed(["THYAO"], interval_sec=1)
    tick = await besleme.fetch_symbol("THYAO")
    assert tick is None
