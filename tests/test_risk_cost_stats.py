"""Risk / maliyet / veri-kaynak tutarlılığı testleri.

Amaç: risk sayılarının TEK kaynaktan (config.yaml guards) gelmesi, Kelly ve
Monte Carlo'nun BRÜT değil NET getiri kullanması, net-kâr kapısının sahte
"hedef" kanıtına dayanmaması ve veri katmanının kaynağını dürüstçe etiketlemesi.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest


def _ohlcv(n: int = 40) -> pd.DataFrame:
    idx = pd.date_range("2025-01-01", periods=n, freq="D")
    close = np.linspace(100.0, 120.0, n)
    return pd.DataFrame({
        "Open": close - 0.2,
        "High": close + 0.5,
        "Low": close - 0.5,
        "Close": close,
        "Volume": np.full(n, 1_000_000.0),
    }, index=idx)


# --------------------------------------------------------------------------
# 1) Trailing DD referansı: tek anahtar + yeni günde sıfırlanma
# --------------------------------------------------------------------------
def test_peak_key_is_single_and_resets_each_day() -> None:
    from ui import risk_brakes as rb

    rb.STATE.write_text(json.dumps({
        "day": "2000-01-01", "day_open_balance": 1000.0,
        "day_peak_balance": 1000.0, "peak_balance": 900.0,
        "start_balance": 1000.0,
    }), encoding="utf-8")

    st = rb.reset_daily_if_needed(950.0)
    assert st["day_peak_balance"] == 950.0
    assert "peak_balance" not in st  # eski ayrı anahtar temizlendi

    # Eski güne ait 1000 TL zirve kalsaydı 874 = %12.6 olur ve tetiklenmezdi.
    breached, msg = rb.drawdown_breached(874.0)
    assert breached is True
    assert "%8" in msg and "TAM DUR" in msg

    # Yeni gün: referans tamamen sıfırlanır.
    rb.STATE.write_text(json.dumps({
        "day": "1999-01-01", "day_open_balance": 2000.0,
        "day_peak_balance": 2000.0,
    }), encoding="utf-8")
    assert rb.reset_daily_if_needed(1000.0)["day_peak_balance"] == 1000.0


def test_limits_come_from_config_and_match_guards() -> None:
    from borsa_bot import guards
    from borsa_bot.config import Config
    from ui import risk_brakes as rb

    g = dict(Config().get("guards", default={}) or {})
    settings = guards.GuardSettings.from_dict(g)
    assert rb.DAILY_LOSS_PCT == pytest.approx(float(g["daily_loss_cap_pct"]) / 100)
    assert rb.DRAWDOWN_TIER1_PCT == pytest.approx(float(g["drawdown_tier1_pct"]))
    assert rb.DRAWDOWN_TIER2_PCT == pytest.approx(float(g["drawdown_tier2_pct"]))
    assert rb.DRAWDOWN_HALT_PCT == pytest.approx(float(g["drawdown_halt_pct"]))
    assert rb.DRAWDOWN_TIER1_PCT == settings.drawdown_tier1_pct
    assert rb.DRAWDOWN_TIER2_PCT == settings.drawdown_tier2_pct
    assert rb.DRAWDOWN_HALT_PCT == settings.drawdown_halt_pct
    assert rb.MAX_DD_PCT == rb.TRAILING_DD_PCT == settings.drawdown_halt_pct / 100

    # 3/5/8 merdiveni davranışı
    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 100.0, "day_peak_balance": 100.0,
    }), encoding="utf-8")
    assert rb.drawdown_tier(97.0)["tier"] == 1
    assert rb.drawdown_tier(97.0)["size_multiplier"] == 0.5
    assert rb.drawdown_tier(95.0)["tier"] == 2
    assert rb.drawdown_tier(92.0)["tier"] == 3

    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 1000.0, "day_realized_pnl": 0.0,
    }), encoding="utf-8")
    assert rb.daily_loss_limit() == pytest.approx(30.0)
    rb.STATE.write_text(json.dumps({
        "day": rb.today(), "day_open_balance": 1000.0, "day_realized_pnl": -30.0,
    }), encoding="utf-8")
    breached, msg = rb.daily_loss_breached()
    assert breached is True and "%3" in msg


# --------------------------------------------------------------------------
# 2) Risk motoru: NET getiri, belirsizlik indirimi, iflas
# --------------------------------------------------------------------------
_RISK = {
    "commission_pct": 0.0015, "slippage_pct": 0.0010, "spread_pct": 0.0010,
    "position_size_pct": 0.10, "stop_loss_pct": 0.05, "initial_capital": 100000,
}


def test_kelly_uses_net_returns_and_wilson_shrinkage() -> None:
    from ui import risk_engine as re

    bt = {"trades": [
        {"type": "EXIT", "pnl_pct": 4.0},
        {"type": "EXIT", "pnl_pct": 3.0},
        {"type": "EXIT", "pnl_pct": -2.0},
        {"type": "EXIT", "pnl_pct": -1.0},
        {"type": "EXIT", "pnl_pct": 2.0},
    ]}
    pnls = re.net_trade_returns(bt, _RISK)
    assert pnls[0] == pytest.approx(0.04 - 0.006)  # %0,6 gidiş-dönüş: 2c+2s+spread
    res = re.kelly_sizing(bt, _RISK)
    assert res["available"] is True
    assert res["return_basis"] == "net"
    assert res["round_trip_cost_pct"] == pytest.approx(0.6)  # 2c+2s+spread
    assert res["win_rate_lower_pct"] <= res["win_rate_pct"]
    assert res["avg_win_pct"] == pytest.approx((0.034 + 0.024 + 0.014) / 3 * 100)

    # Brütte kârlı, nette zararlı strateji -> pozisyon önerisi SIFIR.
    bt2 = {"trades": [{"type": "EXIT", "pnl_pct": 0.6}] * 8
                     + [{"type": "EXIT", "pnl_pct": -0.2}] * 2}
    bad = re.kelly_sizing(bt2, _RISK)
    # Maliyet sonrası HEPSİ zarar → kazanan işlem yok → Kelly fail-closed.
    assert bad["available"] is False or bad.get("kelly_pct", 0) == 0
    assert bad.get("suggested_risk_pct", 0) == 0

    # Gerçek net alan varsa çift maliyet düşümü yapılmaz.
    explicit = {"trades": [{"type": "EXIT", "pnl_pct": 9.0, "net_pnl_pct": 1.0}]}
    assert re.net_trade_returns(explicit, _RISK)[0] == pytest.approx(0.01)


def test_monte_carlo_models_bankruptcy() -> None:
    from ui import risk_engine as re

    bt = {"trades": [
        {"type": "EXIT", "pnl_pct": 10.0},
        {"type": "EXIT", "pnl_pct": -300.0},
        {"type": "EXIT", "pnl_pct": -300.0},
    ]}
    risk = {**_RISK, "position_size_pct": 0.5}
    res = re.monte_carlo(bt, risk, simulations=500, seed=1)
    assert res is not None
    assert res["return_basis"] == "net"
    assert "bankrupt_prob_pct" in res
    assert res["bankrupt_prob_pct"] > 50.0
    assert float(np.min(res["distribution"])) == 0.0   # %1 yapay taban yok
    assert res["worst_pct"] == -100.0
    assert res["prob_loss_pct"] >= res["bankrupt_prob_pct"]


# --------------------------------------------------------------------------
# 3) Net-kâr kapısı: bağımsız kotasyon şart, veri yoksa NO-GO
# --------------------------------------------------------------------------
def test_net_profit_gate_is_not_self_referential(monkeypatch) -> None:
    from ui import net_profit_engine as npe

    # Eski davranış: gate(100, 100*1.015) -> hep geçerdi. Artık NO-GO.
    ok, msg = npe.gate(100.0, 101.5)
    assert ok is False and "NO-GO" in msg and "KANIT DEĞİL" in msg

    # Gözlemlenmiş satış fiyatı net maliyeti karşılamıyorsa da NO-GO.
    ok, msg = npe.gate(100.0, 101.5, observed_sell_px=100.2)
    assert ok is False and "ALIM YOK" in msg

    # Gerçekten gözlemlenen 1.5% edge -> geçer (maliyetler %0.5).
    ok, msg = npe.gate(100.0, 101.5, observed_sell_px=101.5)
    assert ok is True and "GÖZLEMLENEN" in msg

    # Kotasyon kaynağı: emir defteri bid -> son fiyat -> yok.
    monkeypatch.setattr(npe.t, "_request",
                        lambda *a, **k: (True, {"data": {"bids": [["101.2", "3"]]}}))
    assert npe.observed_exit_quote("BTC_TRY") == (101.2, "orderbook_bid")
    monkeypatch.setattr(npe.t, "_request", lambda *a, **k: (True, {"data": {}}))
    monkeypatch.setattr(npe.t, "price", lambda s: 100.0)
    assert npe.observed_exit_quote("BTC_TRY") == (100.0, "last_price")
    monkeypatch.setattr(npe.t, "price", lambda s: None)
    assert npe.observed_exit_quote("BTC_TRY")[0] is None


# --------------------------------------------------------------------------
# 4) Veri katmanı: kaynak etiketi, cache anahtarı, OHLC doğrulaması
# --------------------------------------------------------------------------
def test_data_layer_source_metadata_cache_and_validation(tmp_path, monkeypatch, caplog) -> None:
    from borsa_bot import data as dl
    from borsa_bot.config import Config

    monkeypatch.setattr(dl, "CACHE_DIR", tmp_path)
    cfg = Config()
    frame = _ohlcv()

    class _YF:
        def history(self, **kwargs):
            assert kwargs.get("auto_adjust") is True
            return frame.copy()

    monkeypatch.setattr(dl.yf, "Ticker", lambda symbol: _YF())
    out = dl.fetch("THYAO.IS", cfg, period="1y", interval="1d")
    assert out.attrs["source"] == "yfinance"
    assert out.attrs["adjusted"] is True
    assert out.attrs["fetched_at"]
    assert (tmp_path / "THYAO_IS_1y_1d_yfinance.csv").exists()

    # Yahoo boş döndü -> borsapy yedeği, log + ayrı cache dosyası.
    import borsapy as bp

    class _Borsapy:
        def history(self, **kwargs):
            assert kwargs.get("auto_adjust") is True
            return frame.copy()

    class _EmptyYF:
        def history(self, **kwargs):
            return pd.DataFrame()

    (tmp_path / "THYAO_IS_1y_1d_yfinance.csv").unlink()  # taze cache yedeği engellemesin
    monkeypatch.setattr(dl.yf, "Ticker", lambda symbol: _EmptyYF())
    monkeypatch.setattr(bp, "Ticker", lambda code: _Borsapy())
    with caplog.at_level("WARNING"):
        alt = dl.fetch("THYAO.IS", cfg, period="1y", interval="1d")
    assert alt.attrs["source"] == "borsapy"
    assert alt.attrs["adjusted"] is True
    assert (tmp_path / "THYAO_IS_1y_1d_borsapy.csv").exists()
    assert any("data_source_fallback" in r.message for r in caplog.records)

    # Bozuk OHLC asla döndürülmez.
    (tmp_path / "THYAO_IS_1y_1d_borsapy.csv").unlink()
    bad = frame.copy()
    bad.iloc[5, bad.columns.get_loc("High")] = bad.iloc[5]["Close"] - 5
    monkeypatch.setattr(dl.yf, "Ticker", lambda symbol: type(
        "BadYF", (), {"history": lambda self, **kw: bad.copy()})())
    with pytest.raises(ValueError, match="OHLC invariant"):
        dl.fetch("GARAN.IS", cfg, period="1y", interval="1d")


# --------------------------------------------------------------------------
# 5) Veri bütünlüğü metadata'yı tüketir, kaynak değişimini işaretler
# --------------------------------------------------------------------------
def test_data_integrity_consumes_metadata_and_flags_switches() -> None:
    from ui import data_integrity as di

    frame = _ohlcv(120)
    meta = {"source": "yfinance", "adjusted": True, "fetched_at": "2026-11-24T00:00:00+00:00"}
    frame.attrs.update(meta)
    clean = di.analyze(frame)
    assert clean["level"] == "ok"
    assert clean["source"] == "yfinance" and clean["source_switch"] is False

    switched = frame.copy()
    switched.attrs = {**meta, "source_history": ["yfinance", "borsapy"]}
    flag = di.analyze(switched)
    assert flag["source_switch"] is True
    assert flag["level"] == "suspect"
    assert any("kaynağı değişti" in e["note"] for e in flag["events"])

    # Önceki kontrol farklı kaynaktansa da işaretlenir.
    assert di.analyze(frame, previous={"source": "borsapy"})["source_switch"] is True
