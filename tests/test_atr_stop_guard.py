"""atr_stop sıfıra bölme regressiyon testi — canlı YOK."""

from __future__ import annotations

from ui import market_regime as mr


def test_atr_stop_zero_price_safe():
    for bad in (0, 0.0, -5, None, "x", float("nan")):
        r = mr.atr_stop(bad, "BTC_TRY", frame=None)
        assert r["ok"] is False and r["valid"] is False
        assert r["pct"] == 0.0 and r["live_allowed"] is False


def test_atr_stop_valid_price(monkeypatch):
    # Bu test ATR matematiğini ölçer; parametre kaynağı ortamdan bağımsız olsun.
    from ui import parametre_kaynagi as pk

    monkeypatch.setattr(pk, "deger", lambda ad, sembol=None: 1.2)
    r = mr.atr_stop(50000.0, "BTC_TRY", frame=None)
    assert r["ok"] is True and r["valid"] is True
    assert 0 <= r["pct"] < 100 and r["stop"] < 50000.0
