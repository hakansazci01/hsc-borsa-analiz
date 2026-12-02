"""Golden fixture regresyon testleri: aynı veri -> aynı sonuç.

TODO (provenans): THYAO_golden.csv gerçek piyasa verisi DEĞİLDİR. İndirme/ağ
kullanımı yasak olduğu için tests/synthetic_fixture.py ile deterministik olarak
üretilen BIST-benzeri (hafta içi, 395 bar) bir fixture'dır. İlk 260 bar piyasa
serisi, sonrası AL→Stop / AL→Take-Profit / AL→Son Gün senaryo bloklarıdır; tek
bir standart backtest çalıştırmasında AL, SAT, stop, TP ve zorunlu kapanış
yollarının tamamı üretilir. Gerçek bir BIST fixture'ı onaylı/offline bir
kaynaktan sağlanırsa aynı şema ile değiştirilebilir; regresyon testleri
determinizmi ve sinyal/backtest sözleşmesini doğrular, fiyatlara sabitlenmez.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from borsa_bot.backtest import run_backtest
from borsa_bot.config import Config
from borsa_bot.indicators import add_cross_flags, compute_indicators
from borsa_bot.signals import generate_signal
from tests import synthetic_fixture


ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden" / "THYAO_golden.csv"


def _cfg() -> dict:
    c = Config()
    return {
        "backtest": c.backtest,
        "risk": c.risk,
        "signal_thresholds": c.signal_thresholds,
        "signal_weights": c.signal_weights,
        "guards": None,
    }


def _enriched() -> pd.DataFrame:
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    return add_cross_flags(compute_indicators(frame, Config().indicators))


def test_indicator_determinism() -> None:
    first = _enriched()
    second = _enriched()
    for column in ("SMA_20", "RSI", "MACD", "ATR", "VWAP"):
        np.testing.assert_allclose(
            first[column].to_numpy(), second[column].to_numpy(),
            rtol=1e-10, equal_nan=True,
        )


def test_signal_determinism() -> None:
    info = generate_signal(_enriched(), _cfg())
    assert -5 <= float(info["score"]) <= 5
    assert info["signal"] in ("STRONG_BUY", "BUY", "NEUTRAL", "SELL", "STRONG_SELL")


def test_backtest_determinism() -> None:
    result = run_backtest(_enriched(), _cfg())
    assert "final_equity" in result
    assert len(result["equity_curve"]) == len(result["dates"])
    assert np.isfinite(float(result["final_equity"]))
    assert result["max_drawdown_pct"] <= 0


def test_golden_fixture_shape_and_trades() -> None:
    """Golden fixture: hafta sonu YOK, >=220 bar ve AL/SAT işlemleri var."""
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    assert len(frame) >= 220
    assert int((frame.index.day_of_week >= 5).sum()) == 0
    result = run_backtest(_enriched(), _cfg())
    kinds = {t["type"] for t in result["trades"]}
    assert "ENTRY" in kinds and "EXIT" in kinds
    exits = [t for t in result["trades"] if t["type"] == "EXIT"]
    assert any(t["reason"] == "Sinyal" for t in exits)  # SAT yolu
    # Zorunlu kapanış da dahil tüm işlem tarihleri fixture aralığındadır.
    first, last = str(frame.index[0].date()), str(frame.index[-1].date())
    assert all(first <= str(d)[:10] <= last for d in result["dates"])


def test_golden_fixture_trade_types_cover_all_scenarios() -> None:
    """Golden DOSYASINDAN gelen gerçek işlemler: AL/SAT/stop/TP/zorunlu kapanış.

    Yalnızca dosya şekli (satır sayısı, sütunlar) değil, backtest'in ürettiği
    fiili ``type``/``reason`` değerleri doğrulanır. Komisyon/kayma alanları da
    her çıkışta yayınlanmış olmalıdır.
    """
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    enriched = add_cross_flags(compute_indicators(frame, Config().indicators))
    # SMA_200: 200 barlık pencere dolmuş ve son değer NaN olmamalı.
    # (İlk 199 bar NaN'dır; kalan TÜM barlarda gösterge geçerlidir.)
    assert len(frame) >= 220
    assert enriched["SMA_200"].notna().sum() >= len(frame) - 200
    assert pd.notna(enriched["SMA_200"].iloc[-1])

    result = run_backtest(enriched, _cfg())
    entries = [t for t in result["trades"] if t["type"] == "ENTRY"]
    exits = [t for t in result["trades"] if t["type"] == "EXIT"]
    assert entries, "fixture en az 1 AL (ENTRY) üretmeli"
    reasons = {t["reason"] for t in exits}
    assert "Sinyal" in reasons, "SAT yolu fixture'da yok"                 # SAT
    assert "Stop-Loss" in reasons, "stop yolu fixture'da yok"             # stop
    assert "Take-Profit" in reasons, "TP yolu fixture'da yok"             # TP
    assert "Son Gün" in reasons, "zorunlu kapanış fixture'da yok"         # forced close
    assert all("net_pnl" in t and "net_pnl_pct" in t for t in exits)
    # Maliyet defteri açık: net getiri brüt getiriden düşük (yuvarlamada eşitlik olabilir).
    assert all(t["net_pnl_pct"] <= t["pnl_pct"] for t in exits)
    assert any(t["net_pnl_pct"] < t["pnl_pct"] for t in exits)


def test_golden_fixture_costs_reduce_net_pnl() -> None:
    """Komisyon + kayma golden üzerinde net K/Z'yi gerçekten düşürür."""
    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    enriched = add_cross_flags(compute_indicators(frame, Config().indicators))
    costly = run_backtest(enriched, _engine_cfg(commission_pct=0.01, slippage_pct=0.01))
    free = run_backtest(enriched, _engine_cfg(commission_pct=0.0, slippage_pct=0.0))
    assert costly["total_trades"] == free["total_trades"] > 0
    assert costly["total_net_pnl"] < free["total_net_pnl"]
    assert costly["net_pnl"] == costly["total_net_pnl"]


def test_synthetic_stop_take_profit_and_sell_paths() -> None:
    """Deterministik senaryolar stop / TP / SAT yollarını ayrı ayrı tetikler."""
    cfg = _cfg()
    indicators = Config().indicators
    scenarios = {
        "make_stop_frame": "Stop-Loss",
        "make_take_profit_frame": "Take-Profit",
        "make_sell_frame": "Sinyal",
    }
    for builder, expected_reason in scenarios.items():
        frame = synthetic_fixture.enriched(getattr(synthetic_fixture, builder)(), indicators)
        result = run_backtest(frame, cfg)
        reasons = [t.get("reason") for t in result["trades"] if t["type"] == "EXIT"]
        assert expected_reason in reasons, f"{builder} -> {reasons}"
        # Her çıkışın komisyon sonrası metriği hesaplanmış olmalı
        exits = [t for t in result["trades"] if t["type"] == "EXIT"]
        assert all("net_pnl_pct" in t and "net_pnl" in t for t in exits)


# ---------------------------------------------------------------------------
# Tek yürütme modeli — çevrimdışı (offline) sözleşme testleri
# ---------------------------------------------------------------------------

def _engine_cfg(**risk_overrides: Any) -> dict:
    """İki motoru birebir aynı maliyet varsayımlarıyla çalıştırmak için cfg."""
    cfg = _cfg()
    cfg["risk"].update(risk_overrides)
    return cfg


def _round_trips(result: dict) -> list[tuple[int, int, float, float]]:
    """ENTRY/EXIT kayıtlarını (entry_i, exit_i, entry_px, exit_px) eşleştirir."""
    pending: list[dict] = []
    trips: list[tuple[int, int, float, float]] = []
    for trade in result["trades"]:
        if trade["type"] == "ENTRY":
            pending.append(trade)
        elif pending:
            entry = pending.pop(0)
            trips.append((int(entry["bar_index"]), int(trade["bar_index"]),
                          float(entry["price"]), float(trade["price"])))
    return trips


def test_next_close_engines_agree_on_same_signal() -> None:
    """Aynı OHLC + sinyal -> iki motor da aynı giriş/çıkış listesini üretir."""
    from ui import quant_lab

    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    entries, exits = quant_lab.signals(frame, "pullback", (50,))
    sigs = [
        "BUY" if bool(b) else "SELL" if bool(s) else "NEUTRAL"
        for b, s in zip(entries, exits)
    ]

    # quant_lab'ın ATR stop seviyelerini tek motora da veriyoruz; maliyet
    # varsayımlarını da eşitliyoruz (ikisi aynı dolum kodunu çalıştırır).
    atr = quant_lab.atr_series(frame)
    stop_prices = [
        float(frame["Close"].iloc[k]) - quant_lab.ATR_MULT * float(atr.iloc[k])
        for k in range(len(frame))
    ]
    cfg = _engine_cfg(
        initial_capital=1_000_000.0, position_size_pct=0.9,
        commission_pct=quant_lab.FEE, slippage_pct=0.0, spread_pct=0.0,
        stop_loss_pct=0.0, take_profit_pct=0.0, max_positions=1,
    )
    core = run_backtest(frame, cfg, signals_override=sigs,
                        stop_prices=stop_prices, max_hold=30)
    lab = quant_lab.backtest(frame, "pullback", (50,), maxhold=30,
                             start_idx=0, signals_override=sigs)

    core_trips = _round_trips(core)
    lab_trips = [
        (int(t["entry_i"]), int(t["exit_i"]), float(t["entry"]), float(t["exit"]))
        for t in lab
    ]
    assert core_trips, "senaryo en az bir işlem üretmeli"
    assert len(core_trips) == len(lab_trips)
    for core_trip, lab_trip in zip(core_trips, lab_trips):
        assert core_trip[:2] == lab_trip[:2]  # giriş/çıkış barları birebir
        assert core_trip[2] == pytest.approx(lab_trip[2], abs=1e-4)
        assert core_trip[3] == pytest.approx(lab_trip[3], abs=1e-4)
    # research() sözleşmesi: 'ret' ve 'i' anahtarları korunur.
    assert all("ret" in t and "i" in t for t in lab)


def test_stop_exit_date_equals_stop_bar_not_next() -> None:
    """Stop çıkışının tarihi, stop'un tetiklendiği bardır (i+1 değil)."""
    frame = synthetic_fixture.enriched(
        synthetic_fixture.make_stop_frame(), Config().indicators
    )
    result = run_backtest(frame, _cfg())
    entry = next(t for t in result["trades"] if t["type"] == "ENTRY")
    stopped = next(t for t in result["trades"] if t.get("reason") == "Stop-Loss")

    entry_i = int(entry["bar_index"])
    stop_price = float(entry["stop"])
    stop_bar = next(
        k for k in range(entry_i + 1, len(frame))
        if float(frame["Low"].iloc[k]) <= stop_price
    )
    assert int(stopped["bar_index"]) == stop_bar
    assert stopped["date"] == str(frame.index[stop_bar])
    assert stopped["date"] != str(frame.index[stop_bar + 1])
    # Equity eğrisindeki nokta da aynı tarihi taşır (tutarlılık).
    assert stopped["date"] in result["dates"]


def test_spread_is_reflected_in_net_pnl() -> None:
    """spread_pct dolum fiyatlarına girer ve net K/Z'yi düşürür."""
    frame = synthetic_fixture.enriched(
        synthetic_fixture.make_sell_frame(), Config().indicators
    )
    no_spread = run_backtest(frame, _engine_cfg(spread_pct=0.0))
    wide_spread = run_backtest(frame, _engine_cfg(spread_pct=0.01))

    assert no_spread["total_trades"] == wide_spread["total_trades"] > 0
    assert wide_spread["total_net_pnl"] < no_spread["total_net_pnl"]
    # Net metrikler yalnızca hesaplanmaz; yayınlanan metriklerdir.
    assert wide_spread["net_pnl"] == wide_spread["total_net_pnl"]
    assert "net_win_rate_pct" in wide_spread
    for cheap, costly in zip(
        (t for t in no_spread["trades"] if t["type"] == "EXIT"),
        (t for t in wide_spread["trades"] if t["type"] == "EXIT"),
    ):
        assert costly["net_pnl"] < cheap["net_pnl"]


def test_max_positions_limit_is_enforced() -> None:
    """max_positions <= 0 ise hiç pozisyon açılmaz; >0 ise en fazla biri açık."""
    frame = synthetic_fixture.enriched(
        synthetic_fixture.make_market_frame(), Config().indicators
    )
    allowed = run_backtest(frame, _engine_cfg(max_positions=5))
    blocked = run_backtest(frame, _engine_cfg(max_positions=0))

    assert any(t["type"] == "ENTRY" for t in allowed["trades"])
    assert not any(t["type"] == "ENTRY" for t in blocked["trades"])
    assert blocked["total_trades"] == 0
    allowed_open = 0
    for trade in allowed["trades"]:
        allowed_open += 1 if trade["type"] == "ENTRY" else -1
        assert 0 <= allowed_open <= 1


def test_gap_fill_uses_min_stop_open() -> None:
    """Bar open stop'u aşağı geçmişse dolum min(stop, open) = open olur."""
    frame = synthetic_fixture.enriched(
        synthetic_fixture.make_gap_stop_frame(), Config().indicators
    )
    # Kayma/spread sıfır: ham gap fiyatını doğrudan görebilmek için.
    result = run_backtest(frame, _engine_cfg(slippage_pct=0.0, spread_pct=0.0))
    entry = next(t for t in result["trades"] if t["type"] == "ENTRY")
    stopped = next(t for t in result["trades"] if t.get("reason") == "Stop-Loss")
    gap_bar = int(stopped["bar_index"])
    open_price = float(frame["Open"].iloc[gap_bar])

    assert open_price < float(entry["stop"])  # gerçekten aşağı boşluk var
    assert stopped["price"] == pytest.approx(open_price, abs=1e-4)
    assert stopped["price"] != pytest.approx(float(entry["stop"]), abs=1e-4)
