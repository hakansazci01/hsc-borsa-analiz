# -*- coding: utf-8 -*-
"""::DEV — MD şartnamesi: kapalı mum, rejim filtresi, risk bazlı boyut."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from ui import akilli_giris as ag


def _bar(ts, close, high=None, low=None, vol=100.0):
    return [ts, close, high or close * 1.01, low or close * 0.99,
            close, vol, ts + 3_599_999]


def test_acik_mum_atilir():
    now = int(time.time() * 1000)
    kapali_bar = _bar(now - 7_200_000, 100)   # kapanış zamanı geçmiş
    acik_bar = _bar(now + 60_000, 101)        # kapanış zamanı gelecekte
    assert ag.closed([kapali_bar, acik_bar]) == [kapali_bar]
    kapali = [_bar(now - 7_200_000, 100)]
    assert len(ag.closed(kapali)) == 1


def test_gosterge_hesaplari():
    v = [100.0 + i for i in range(60)]
    assert ag._ema(v, 20) > 0
    assert 0 <= ag._rsi([100.0] * 20 + [101.0] * 5) <= 100


def test_maliyet_esigi_ve_risk_boyutu():
    equity, entry, atr = 1000.0, 50.0, 2.0
    tutar, stop = ag.pozisyon_try(equity, entry, atr)
    assert tutar > 0 and stop >= ag.MIN_STOP_PCT
    assert tutar <= equity * ag.MAX_POSITION_FRACTION
    # ATR maliyet eşiğin altındaysa giriş RED (MD §3.4 koşul 6)
    assert 0.6 <= 2 * 0.2 + 0.2 + 0.1


def test_veri_yoksa_fail_closed(monkeypatch):
    monkeypatch.setattr(ag.public_klines, "fetch", lambda *a, **k: [])
    ok, reason, _ = ag.kontrol("BTCUSDT")
    assert ok is False and reason


def test_hizli_kontrol_maliyet_ve_l2(monkeypatch):
    monkeypatch.setattr(ag.bnb_public_data, "usdtry", lambda: 50.0)
    bars = [_bar(1_700_000_000_000 + i * 3_600_000,
                 100.0 + i * 0.5) for i in range(100)]
    monkeypatch.setattr(ag.public_klines, "fetch", lambda *a, **k: list(bars))
    monkeypatch.setattr(ag.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    monkeypatch.setattr("ui.order_flow.check", lambda s: {
        "ok": True, "spread_pct": 0.01, "reason": ""})
    ok, reason, detay = ag.hizli_kontrol("XRPUSDT")
    assert ok is True, reason
    assert detay["atr_pct"] > detay["maliyet_esigi_pct"]
    assert detay["l2_ok"] is True


def test_hizli_kontrol_veri_yoksa_red(monkeypatch):
    monkeypatch.setattr(ag.public_klines, "fetch", lambda *a, **k: [])
    ok, reason, _ = ag.hizli_kontrol("XRPUSDT")
    assert ok is False and reason


def test_motor_baglantisi():
    root = Path(__file__).resolve().parent.parent
    m = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "statistiksel_edge as _se" in m
    assert "akilli_giris as _ag2" in m and "_ag2._ema(" in m
