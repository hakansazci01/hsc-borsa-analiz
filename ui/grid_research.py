"""KÂR ODAKLI GRID ARAŞTIRMASI — yalnızca gerçek Binance TR BTC_TRY verisi.

HARD RULES:
- EMİR YOK, ağa trade isteği YOK, secret YOK, config.yaml'a YAZMA YOK.
- Canlı emir ASLA otomatik açılmaz (``live_enabled`` her zaman False).
- Veri TEK kaynaktan gelir: ``ui.binance_tr_bot.klines`` (Binance TR).
  Global Binance çağrısı yoktur; import anında ağ YOK (lazy import).
- Maliyetler dürüstçe düşülür: taker komisyonu girişte VE çıkışta, yay
  (spread) iki yarıya bölünerek, kayma (slippage) iki yönde; ``net <= 0``
  olan işlem ASLA kazanan sayılmaz.
- Parametreler veriden (ATR/volatilite) ve sermayeden türetilir; martingale,
  aralığı genişletme ve katman çarpma yoktur.
- Zorunlu walk-forward (çakışmayan train/test + purge/embargo). HER parametre
  kombinasyonu — başarılı veya başarısız — ``ui.trial_ledger.record``
  içine getiri serisiyle birlikte yazılır.
- ``edge_found`` yalnızca ölçülmüş kanıtla True olur; eşikler sağlanmazsa
  açık gerekçelerle False döner.

Not: ``borsa_bot.backtest.run_walk_forward`` tek pozisyonlu sinyal motorudur;
grid çevrimleri çok katmanlı olduğu için bu motorla uyumlu değildir. Bunun
yerine aynı modülün ``walk_forward_folds`` yardımcısıyla (purge/embargo'l,
çakışmayan) kendi fold'larımızı kurarız — tek pencereye sessizce düşülmez.
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from borsa_bot.backtest import walk_forward_folds
from borsa_bot.config import Config
from ui import auth

if TYPE_CHECKING:
    from collections.abc import Callable

SYMBOL = "BTC_TRY"
DEFAULT_INTERVAL = "15m"
DEFAULT_LIMIT = 800
MIN_BARS = 120
ATR_PERIOD_DEFAULT = 14
GAP_MULTIPLIERS = (1.0, 1.5, 2.5)
MAX_LAYERS_CAP = 5  # Meta AI ortak önerisi ile grid_strategy.py ile aynı cap


class _EdgeVerdict(dict):
    """Sözlük API'si + doğrudan ``bool(verdict)`` kullanımı (edge_found)."""

    __slots__ = ()

    def __bool__(self) -> bool:
        return self.get("edge_found") is True


# ``_FILE`` ile biten yollar test izolasyonu (tests/conftest.py) tarafından
# otomatik olarak sandbox'a yönlendirilir — canlı users/ dosyasına yazılmaz.
SNAPSHOT_FILE = auth.USERS_DIR / "grid_research_snapshot.json"


# --------------------------------------------------------------------- yardımcı

def is_btc_try(symbol: Any) -> bool:
    return str(symbol or "").strip().upper() == SYMBOL


def assert_symbol(symbol: Any) -> None:
    """Grid fonksiyonlarına yasaklı sembol girişini açıkça reddet."""
    if not is_btc_try(symbol):
        raise ValueError("grid research yalnızca BTC_TRY ile çalışır")


def _number(value: Any, default: float | None = None) -> float | None:
    if isinstance(value, bool) or value is None:
        return default
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    if not math.isfinite(out):
        return default
    return out


def _section(settings: Any, name: str) -> dict[str, Any]:
    if not isinstance(settings, dict):
        return {}
    value = settings.get(name)
    return value if isinstance(value, dict) else {}


def _default_settings() -> dict[str, Any]:
    """Yapılandırmayı salt okunur olarak yükle (çağrı anında, import'ta değil)."""
    try:
        cfg = Config()
        return {
            "risk": dict(cfg.get("risk", default={}) or {}),
            "trading": dict(cfg.get("trading", default={}) or {}),
            "strategy": dict(cfg.get("strategy", default={}) or {}),
            "indicators": dict(cfg.get("indicators", default={}) or {}),
        }
    except Exception:
        return {}


def _settings(settings: dict[str, Any] | None) -> dict[str, Any]:
    return dict(settings) if isinstance(settings, dict) else _default_settings()


def _costs(settings: dict[str, Any] | None) -> dict[str, float]:
    """Gerçekçi gidiş-dönüş maliyet modeli — TEK kaynak ``ui.fee_model``.

    ``fee_model.from_config`` config.yaml ``risk`` bloğunu okur; varsayılanlar
    mevcut davranışla aynıdır (regresyon yok).
    """
    from ui import fee_model  # lazy: import sırasında config okunmaz
    model = fee_model.from_config(_settings(settings))
    return {
        "commission_pct": model["commission_pct"],
        "spread_pct": model["spread_pct"],
        "slippage_pct": model["slippage_pct"],
        # komisyon 2×, yay 1× (yarı yarıya), kayma 2×
        "round_trip_cost_pct": model["round_trip_taker_pct"],
    }


def _fetch_klines(
    symbol: str,
    interval: str = DEFAULT_INTERVAL,
    limit: int = DEFAULT_LIMIT,
    fetch_fn: Callable[..., pd.DataFrame | None] | None = None,
) -> pd.DataFrame | None:
    """Tek veri kaynağı: Binance TR klines. Lazy import — import'ta ağ YOK."""
    assert_symbol(symbol)
    if fetch_fn is not None:
        raw = fetch_fn(symbol, interval, int(limit))
    else:
        from ui import binance_tr_bot  # lazy: modül import edilirken ağ yok
        raw = binance_tr_bot.klines(symbol, interval, int(limit))
    if raw is None or not isinstance(raw, pd.DataFrame) or raw.empty:
        return None
    needed = ("Open", "High", "Low", "Close", "Volume")
    if any(col not in raw.columns for col in needed):
        return None
    frame = raw[list(needed)].apply(pd.to_numeric, errors="coerce").dropna()
    if frame.empty or (frame[list(needed)] <= 0).any().any():
        return None
    return frame.reset_index(drop=True)


def _atr_pct(frame: pd.DataFrame, period: int = ATR_PERIOD_DEFAULT) -> float | None:
    """ATR/Close oranı (medyan) — grid aralığının veriden türetilmiş ölçüsü."""
    close = frame["Close"].astype(float)
    high = frame["High"].astype(float)
    low = frame["Low"].astype(float)
    prev = close.shift(1)
    true_range = pd.concat(
        [high - low, (high - prev).abs(), (low - prev).abs()], axis=1
    ).max(axis=1)
    atr = true_range.rolling(max(2, int(period)), min_periods=max(2, int(period))).mean()
    ratio = (atr / close).replace([np.inf, -np.inf], np.nan).dropna()
    if ratio.empty:
        return None
    value = float(ratio.tail(max(period, 14) * 3).median())
    return value if math.isfinite(value) and value > 0 else None


def _layer_cap(settings: dict[str, Any] | None) -> dict[str, Any]:
    """Katman sayısı sermaye ve ``trading.min_order_try`` ile sınırlıdır."""
    cfg = _settings(settings)
    trading, strategy = _section(cfg, "trading"), _section(cfg, "strategy")
    capital = max(0.0, _number(trading.get("initial_capital_try"), 506.33) or 0.0)
    exposure = max(0.0, min(100.0, _number(trading.get("max_exposure_pct"), 20.0) or 0.0))
    min_ticket = max(0.0, _number(trading.get("min_order_try"), 5.0) or 0.0)
    max_cfg = int(max(1, min(MAX_LAYERS_CAP, _number(strategy.get("max_grid_layers"), 3) or 3)))
    budget = capital * exposure / 100.0
    by_capital = int(budget / min_ticket) if min_ticket > 0 else max_cfg
    cap = max(1, min(max_cfg, by_capital))
    return {
        "capital_try": round(capital, 8),
        "exposure_pct": round(exposure, 8),
        "budget_try": round(budget, 8),
        "min_order_try": round(min_ticket, 8),
        "max_layers_config": max_cfg,
        "max_layers": cap,
    }


def _gap_candidates(
    settings: dict[str, Any] | None, atr: float | None, costs: dict[str, float]
) -> list[float]:
    """ATR'den türetilmiş, maliyet tabanının altına inmeyen aralık adayları."""
    floor = max(4.0 * costs["commission_pct"], 2.0 * costs["spread_pct"])
    if floor <= 0:
        floor = 1e-6
    base = atr if (atr is not None and atr > 0) else floor * 1.5
    return sorted({round(max(base * mult, floor), 8) for mult in GAP_MULTIPLIERS})


def cycle_fills(buy_level: float, sell_level: float, costs: dict[str, float]) -> tuple[float, float]:
    """Limit dolumları: yayın yarısı + kayma her yönde (gerçekçi)."""
    half = costs["spread_pct"] / 2.0
    buy_fill = buy_level * (1.0 + half + costs["slippage_pct"])
    sell_fill = sell_level * (1.0 - half - costs["slippage_pct"])
    return buy_fill, sell_fill


def cycle_net_pct(buy_fill: float, sell_fill: float, costs: dict[str, float]) -> dict[str, Any]:
    """Tek çevrimin brüt/net getirisi — komisyon İKİ yönde de düşülür."""
    commission = costs["commission_pct"]
    entry = buy_fill * (1.0 + commission)
    exit_ = sell_fill * (1.0 - commission)
    net = (exit_ - entry) / entry * 100.0 if entry > 0 else -100.0
    gross = (sell_fill - buy_fill) / buy_fill * 100.0 if buy_fill > 0 else -100.0
    return {
        "gross_pct": round(gross, 6),
        "net_pct": round(net, 6),
        "is_gross_win": gross > 0,
        "is_net_win": is_net_win(net),
    }


def is_net_win(value: Any) -> bool:
    """NET kazanan tanımı: ``net_pct > 0`` (sıfır kazanan DEĞİL)."""
    number = _number(value)
    return number is not None and number > 0.0


def cycle_result(
    buy_level: float, sell_level: float, costs: dict[str, float]
) -> dict[str, Any]:
    buy_fill, sell_fill = cycle_fills(buy_level, sell_level, costs)
    result = cycle_net_pct(buy_fill, sell_fill, costs)
    result.update({"buy_level": buy_level, "sell_level": sell_level,
                   "buy_fill": buy_fill, "sell_fill": sell_fill})
    return result


def _metrics(returns: list[float], gross: list[float] | None = None) -> dict[str, Any]:
    """NET metrikler — brüt kazanan NET kazanan sayılmaz."""
    clean = [float(x) for x in returns if math.isfinite(float(x))]
    n = len(clean)
    expectancy = sum(clean) / n if n else 0.0
    net_wins = [x for x in clean if is_net_win(x)]
    net_losses = [x for x in clean if x < 0]
    gross_profit, gross_loss = sum(net_wins), abs(sum(net_losses))
    profit_factor = round(gross_profit / gross_loss, 4) if gross_loss > 0 else None
    equity, peak, worst = 1.0, 1.0, 0.0
    for value in clean:
        equity *= 1.0 + value / 100.0
        peak = max(peak, equity)
        worst = min(worst, (equity - peak) / peak * 100.0 if peak > 0 else 0.0)
    return {
        "trades": n,
        "net_wins": len(net_wins),
        "net_losses": len(net_losses),
        "net_expectancy_pct": round(expectancy, 6),
        "profit_factor": profit_factor,
        "max_drawdown_pct": round(abs(worst), 4),
        "returns": clean,
        "gross_returns": [float(x) for x in (gross or []) if math.isfinite(float(x))],
    }


def adx_series(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    """Wilder ADX(period) — yalnızca OHLC'den, ağ/YOK, fail-closed.

    Bozuk/eksik veride NaN döner; çağıran rejim kapısını açık bırakmaz.
    """
    cols = ("High", "Low", "Close")
    if frame is None or frame.empty or any(c not in frame.columns for c in cols):
        return pd.Series(dtype="float64")
    p = max(2, int(period))
    h, low, c = (frame[x].astype(float) for x in cols)
    ph, pl = h.shift(1), low.shift(1)
    up, down = h - ph, pl - low
    plus_dm = ((up > down) & (up > 0)).astype(float) * up.clip(lower=0)
    minus_dm = ((down > up) & (down > 0)).astype(float) * down.clip(lower=0)
    tr = pd.concat([(h - low).abs(), (h - c.shift(1)).abs(), (low - c.shift(1)).abs()],
                   axis=1).max(axis=1)
    alpha = 1.0 / p
    atr = tr.ewm(alpha=alpha, adjust=False).mean()
    pdi = 100.0 * plus_dm.ewm(alpha=alpha, adjust=False).mean() / atr.replace(0, float("nan"))
    mdi = 100.0 * minus_dm.ewm(alpha=alpha, adjust=False).mean() / atr.replace(0, float("nan"))
    denom = (pdi + mdi).replace(0, float("nan"))
    dx = 100.0 * (pdi - mdi).abs() / denom
    return dx.ewm(alpha=alpha, adjust=False).mean().fillna(0.0)


def atr_series(frame: pd.DataFrame, period: int = 14) -> pd.Series:
    """Wilder ATR(period)/Close yüzdesi — Meta Döngü2/Tur1 filtresi için.

    Ağ/YOK, yazma YOK. Bozuk veride boş seri döner (fail-closed).
    """
    cols = ("High", "Low", "Close")
    if frame is None or frame.empty or any(c not in frame.columns for c in cols):
        return pd.Series(dtype="float64")
    p = max(2, int(period))
    h, low, c = (frame[x].astype(float) for x in cols)
    pc = c.shift(1)
    tr = pd.concat([(h - low).abs(), (h - pc).abs(), (low - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1.0 / p, adjust=False).mean()
    return (atr / c.replace(0, float("nan")) * 100.0).fillna(0.0)


def simulate_grid(
    frame: pd.DataFrame,
    gap_pct: float,
    layers: int,
    costs: dict[str, float],
    recenter: bool = False,
    execution: str = "taker",
    maker_penetration_pct: float = 0.001,
    regime_gate: float | None = None,
    atr_gate: float | None = None,
    stop_loss_pct: float | None = None,
    session_hours: tuple[int, int] | None = None,
    take_profit_pct: float | None = None,
) -> dict[str, Any]:
    """Dar spot grid simülasyonu — sabit boyutlu katman, martingale YOK.

    Bir alım katmanı ``buy_level``'da dolduğunda satış seviyesi bir üst
    kademedir (``buy_level * (1 + gap)``). Aynı barda hem alım hem satım
    tetiklenirse satım önce işlenir (aynı-bar çevrim sayılmaz — temkinli).

    Meta AI Tur-2 (``recenter=True``): fiyat bandı terk ederse merkez yeni
    fiyata taşınır, **gap ve kademe sayısı aynı kalır** (auto_widen YOK).
    Açık katmanlar maliyetli kapatılır; recenter zararı gizlemez.

    Meta AI Tur-4 (``execution="maker"``): backtest'in taker gibi yay+kayma
    ödemesi yerine post-only limit emir modellenir. Dolum yalnızca fiyat
    limit seviyesini ``maker_penetration_pct`` kadar GEÇERSE olur; aksi halde
    emir kuyrukta kalır ve DOLMAZ (sahte dolum yok). Maker komisyonu taker'ın
    %60'ı (Binance TR maker ~0.10 / taker ~0.15; BNB indirimi varsayılmadı).
    Zorunlu kapanışlar (recenter/son) her zaman taker maliyetiyle yapılır.

    ``execution`` yalnızca "taker" veya "maker" kabul edilir; diğer değer
    fail-closed olarak "taker"a düşer ve sonuçta belirtilir.
    """
    mode = str(execution or "taker").strip().lower()
    if mode not in ("taker", "maker"):
        mode = "taker"
    maker = mode == "maker"
    penetration = _number(maker_penetration_pct, 0.001) or 0.0
    penetration = max(0.0, penetration)
    gate = _number(regime_gate) if regime_gate is not None else None
    gate = gate if (gate is not None and gate > 0) else None
    adx = adx_series(frame) if gate is not None else None
    atr_floor = _number(atr_gate) if atr_gate is not None else None
    atr_floor = atr_floor if (atr_floor is not None and atr_floor > 0) else None
    atr = atr_series(frame) if atr_floor is not None else None
    stop = _number(stop_loss_pct) if stop_loss_pct is not None else None
    stop = stop if (stop is not None and stop > 0) else None
    tp = _number(take_profit_pct) if take_profit_pct is not None else None
    tp = tp if (tp is not None and tp > 0) else None
    # Meta C2T4: seans filtresi — UTC index'i İstanbul saatine çevir.
    session_blocked_total = 0
    session_local = None
    if (session_hours is not None
            and isinstance(getattr(frame, "index", None), pd.DatetimeIndex)):
        try:
            idx = frame.index
            if idx.tz is None:
                idx = idx.tz_localize("UTC")
            session_local = idx.tz_convert("Europe/Istanbul").hour.to_numpy()
        except Exception:
            session_local = None

    if frame is None or frame.empty or not math.isfinite(gap_pct) or gap_pct <= 0:
        empty = _metrics([])
        empty.update({"recenter_count": 0, "execution": mode,
                      "orders_filled": 0, "orders_missed": 0, "fill_rate_pct": None,
                      "regime_gate": gate, "regime_blocked_bars": 0,
                      "atr_gate": atr_floor, "atr_blocked_bars": 0,
                      "stop_loss_pct": stop, "stops_triggered": 0,
                      "session_hours": session_hours, "session_blocked_bars": 0,
                      "take_profit_pct": tp})
        return empty
    layers = max(1, int(layers))
    anchor = float(frame["Close"].iloc[0])

    def _levels(a: float) -> list[float]:
        return [a * (1.0 - k * gap_pct) for k in range(1, layers + 1)]

    buy_levels = _levels(anchor)
    half = costs["spread_pct"] / 2.0
    slip = costs["slippage_pct"]
    maker_costs = dict(costs)
    # Meta 12/13: resmi Binance spot maker=taker; eski ×0.6 kaldırıldı.
    maker_costs["commission_pct"] = costs["commission_pct"]
    maker_costs["spread_pct"] = 0.0
    maker_costs["slippage_pct"] = 0.0
    open_positions: list[dict[str, float]] = []
    blocked_levels: set[float] = set()  # stop olan kademe tekrar açılmaz (Meta C2T3)
    returns: list[float] = []
    gross: list[float] = []
    recenter_count = 0
    orders_filled = 0
    orders_missed = 0
    regime_blocked_bars = 0
    atr_blocked_total = 0
    stops_triggered = 0
    band = gap_pct * layers  # range_exit_rule ile aynı yarı genişlik

    def _record(buy_fill: float, sell_fill: float, use_maker: bool) -> None:
        cycle = cycle_net_pct(buy_fill, sell_fill, maker_costs if use_maker else costs)
        returns.append(cycle["net_pct"])
        gross.append(cycle["gross_pct"])

    def _close_all(price: float) -> None:  # zorunlu kapanış -> taker
        for position in open_positions:
            _record(position["buy_fill"], price * (1.0 - half - slip), False)
        open_positions.clear()

    for bar_i, row in enumerate(frame[["Open", "High", "Low", "Close"]].itertuples(index=False, name=None)):
        open_price, high, low, close = (float(x) for x in row)
        # 0) RECENTER — band dışına çıkışta merkez kaydır, genişlik SABİT kalsın.
        if recenter and (close > anchor * (1.0 + band) or close < anchor * (1.0 - band)):
            _close_all(close)
            anchor = close
            buy_levels = _levels(anchor)
            recenter_count += 1
        # 0b) STOP-LOSS — aynı barda hem stop hem hedef varsa STOP önce (temkinli).
        if stop is not None:
            for position in list(open_positions):
                stop_price = position["buy_fill"] * (1.0 - stop)
                if low <= stop_price:
                    fill = min(stop_price, open_price) * (1.0 - half - slip)
                    _record(position["buy_fill"], fill, False)  # zorunlu -> taker
                    blocked_levels.add(position["buy_level"])
                    open_positions.remove(position)
                    stops_triggered += 1
        # 1) Önce satış: açık katmanın bir üst kademesi temas edildiyse kapat.
        for position in list(open_positions):
            sell_level = position["buy_level"] * (1.0 + (tp if tp is not None else gap_pct))
            if high >= sell_level:
                if maker and high < sell_level * (1.0 + penetration):
                    orders_missed += 1  # kuyrukta kaldı, dolmadı
                    continue
                sell_fill = (sell_level if maker
                             else max(sell_level, open_price) * (1.0 - half - slip))
                _record(position["buy_fill"], sell_fill, maker)
                orders_filled += 1
                open_positions.remove(position)
        # 2) Sonra alım: boş kademelere sabit notional ile gir (martingale yok).
        # Meta H5 rejim kapısı: ADX >= eşik ise YENİ ALIM YOK (kapanışlar serbest).
        regime_blocked = False
        if gate is not None and adx is not None and bar_i < len(adx):
            current_adx = float(adx.iloc[bar_i])
            if math.isfinite(current_adx) and current_adx >= gate:
                regime_blocked = True
                regime_blocked_bars += 1
        # Meta Döngü2/Tur1: ATR(14) 4h <= eşik ise DURAKLAT + gölge (yeni alım yok).
        if atr_floor is not None and atr is not None and bar_i < len(atr):
            current_atr = float(atr.iloc[bar_i])
            if math.isfinite(current_atr) and current_atr <= atr_floor:
                regime_blocked = True
                atr_blocked_total += 1
        if session_local is not None and bar_i < len(session_local):
            hour = int(session_local[bar_i])
            if not (int(session_hours[0]) <= hour < int(session_hours[1])):
                regime_blocked = True
                session_blocked_total += 1
        active = {p["buy_level"] for p in open_positions}
        for level in buy_levels if not regime_blocked else []:
            if len(open_positions) >= layers:
                break
            if level in active or level in blocked_levels:
                continue
            if low <= level:
                if maker and low > level * (1.0 - penetration):
                    orders_missed += 1  # seviyeye değdi ama kuyruğa girmedi
                    continue
                buy_fill = level if maker else min(level, open_price) * (1.0 + half + slip)
                open_positions.append({"buy_level": level, "buy_fill": buy_fill})
                active.add(level)
                orders_filled += 1

    # Açık kalan katmanlar son kapanışta kapatılır (zorunlu -> taker, maliyetli).
    last_close = float(frame["Close"].iloc[-1])
    for position in open_positions:
        _record(position["buy_fill"], last_close * (1.0 - half - slip), False)

    total_orders = orders_filled + orders_missed
    metrics = _metrics(returns, gross)
    metrics.update({
        "open_positions_at_end": len(open_positions),
        "recenter_count": recenter_count,
        "execution": mode,
        "orders_filled": orders_filled,
        "orders_missed": orders_missed,
        "fill_rate_pct": round(100.0 * orders_filled / total_orders, 4) if total_orders else None,
        "regime_gate": gate,
        "regime_blocked_bars": regime_blocked_bars,
        "atr_gate": atr_floor,
        "atr_blocked_bars": atr_blocked_total,
        "stop_loss_pct": stop,
        "stops_triggered": stops_triggered,
        "session_hours": session_hours,
        "session_blocked_bars": session_blocked_total,
        "take_profit_pct": tp,
    })
    return metrics


# --------------------------------------------------------------------- karar

def evaluate_edge(metrics: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
    """GO/NO-GO — gerekçeli, ölçülmüş metriklerden; eşikler asla gevşetilmez.

    ``edge_found`` True OLMASI İÇİN (hepsi zorunlu):
    test NET beklenti > 0, DSR >= 0.95, PBO < 0.10, işlem >= 30,
    maliyetler uygulanmış ve walk-forward doğrulanmış.
    """
    values: dict[str, Any] = dict(metrics or {})
    values.update(kwargs)

    def _num(key: str) -> float | None:
        return _number(values.get(key))

    failed: list[str] = []
    exp = _num("test_net_expectancy_pct")
    if exp is None or exp <= 0:
        failed.append("test NET beklenti > 0 değil")
    dsr = _num("dsr")
    if dsr is None or dsr < 0.95:
        failed.append("DSR >= 0.95 değil")
    pbo = _num("pbo")
    if pbo is None or pbo >= 0.10:
        failed.append("PBO < 0.10 değil")
    trades = _num("trades")
    if trades is None or trades < 30:
        failed.append("işlem sayısı >= 30 değil")
    if values.get("costs_applied") is not True:
        failed.append("maliyetler (komisyon+işlem+yay+kayma) uygulanmadı")
    if values.get("walk_forward_verified") is not True:
        failed.append("doğrulanmış walk-forward yok (tek pencere kabul edilmez)")

    # Eşikler TEK kaynaktan (order_gate.EDGE_THRESHOLDS) — kopya literal yok.
    try:
        from ui import order_gate as _og

        _th = _og.EDGE_THRESHOLDS
        thresholds = {
            "dsr_min": _th["dsr_min"],
            "pbo_max": _th["pbo_max"],
            "min_trades": _th["min_trades"],
            "test_expectancy_min": _th["oos_expectancy_min"],
        }
    except Exception:
        thresholds = {"dsr_min": 0.95, "pbo_max": 0.10,
                      "min_trades": 30, "test_expectancy_min": 0.0}

    return _EdgeVerdict(
        edge_found=not failed,
        failed_reasons=failed,
        thresholds=thresholds,
        measured={
            "test_net_expectancy_pct": exp, "dsr": dsr, "pbo": pbo,
            "trades": int(trades) if trades is not None else None,
            "costs_applied": bool(values.get("costs_applied")),
            "walk_forward_verified": bool(values.get("walk_forward_verified")),
        },
    )


def validate_contract(contract: Any) -> dict[str, Any] | None:
    """Kontratı yapısal olarak doğrula — geçersizse None (fail-closed)."""
    if not isinstance(contract, dict):
        return None
    if not is_btc_try(contract.get("symbol")) or not is_btc_try(contract.get("single_pair")):
        return None
    if contract.get("go") is not True:
        return None
    if contract.get("martingale") is not False or contract.get("signal_only_entry") is not False:
        return None
    if contract.get("auto_widen") is not False or contract.get("auto_multiply") is not False:
        return None
    gap, floor = _number(contract.get("gap_pct")), _number(contract.get("gap_floor_pct"))
    layers, max_layers = _number(contract.get("layers")), _number(contract.get("max_layers"))
    qty, min_ticket = _number(contract.get("qty_per_layer")), _number(contract.get("min_order_try"))
    if gap is None or floor is None or gap <= 0 or gap < floor:
        return None
    if layers is None or max_layers is None or not (1 <= layers <= max_layers <= MAX_LAYERS_CAP):
        return None
    if qty is None or min_ticket is None or qty < min_ticket:
        return None
    out = dict(contract)
    out["validated"] = True
    return out


def _build_contract(
    best: dict[str, Any], settings: dict[str, Any] | None, costs: dict[str, float]
) -> dict[str, Any]:
    cfg = _settings(settings)
    limits = _layer_cap(cfg)
    floor = max(4.0 * costs["commission_pct"], 2.0 * costs["spread_pct"])
    gap = float(best["params"]["gap_pct"])
    layers = int(best["params"]["layers"])
    qty = limits["budget_try"] / layers if layers > 0 else 0.0
    violations: list[str] = []
    if gap < floor:
        violations.append("gap < max(4*komisyon, 2*yay)")
    if not (1 <= layers <= limits["max_layers"]):
        violations.append("katman sayısı sermaye/min_order_try sınırı dışında")
    if qty < limits["min_order_try"]:
        violations.append("katman başı tutar min_order_try altında")
    return {
        "go": not violations,
        "symbol": SYMBOL,
        "single_pair": SYMBOL,
        "source": "ui.grid_research (gerçek veri)",
        "gap_pct": round(gap, 8),
        "gap_floor_pct": round(floor, 8),
        "layers": layers,
        "max_layers": limits["max_layers"],
        "max_layers_config": limits["max_layers_config"],
        "capital_try": limits["capital_try"],
        "exposure_pct": limits["exposure_pct"],
        "budget_try": limits["budget_try"],
        "qty_per_layer": round(qty, 8),
        "min_order_try": limits["min_order_try"],
        "commission": costs["commission_pct"],
        "spread_pct": costs["spread_pct"],
        "slippage_pct": costs["slippage_pct"],
        "round_trip_cost_pct": costs["round_trip_cost_pct"],
        "martingale": False,
        "martingale_disabled": True,
        "signal_only_entry": False,
        "auto_widen": False,
        "auto_multiply": False,
        "violations": violations,
        "reason": "; ".join(violations) if violations else "",
    }


def _load_snapshot() -> dict[str, Any]:
    path = Path(SNAPSHOT_FILE)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def best_contract(snapshot: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Son araştırmanın DOĞRULANMış grid kontratı — yoksa/bozuksa None."""
    snap = snapshot if isinstance(snapshot, dict) else _load_snapshot()
    return validate_contract(snap.get("best_contract"))


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _failure(reasons: list[str], symbol: str = SYMBOL, **extra: Any) -> dict[str, Any]:
    out = {
        "ok": False, "symbol": symbol, "combinations": [], "best_contract": None,
        "train_net_expectancy_pct": None, "test_net_expectancy_pct": None,
        "profit_factor": None, "max_drawdown_pct": None,
        "dsr": {"available": False}, "pbo": {"available": False},
        "edge_found": False, "failed_reasons": list(reasons),
        "live_enabled": False, "growth_allowed": False,
    }
    out.update(extra)
    return out


# --------------------------------------------------------------------- ana API

def research(
    symbol: str = SYMBOL,
    *,
    settings: dict[str, Any] | None = None,
    interval: str = DEFAULT_INTERVAL,
    limit: int = DEFAULT_LIMIT,
    windows: int = 4,
    purge_bars: int = 30,
    embargo_bars: int = 3,
    ledger_path: str | Path | None = None,
    fetch_fn: Callable[..., pd.DataFrame | None] | None = None,
    write_snapshot: bool = True,
    execution: str = "taker",
    maker_penetration_pct: float = 0.001,
    regime_gate: float | None = None,
    recenter: bool = False,
    atr_gate: float | None = None,
) -> dict[str, Any]:
    """Gerçek Binance TR verisiyle kâr odaklı grid araştırması.

    ``fetch_fn`` yalnızca testlerde klines taklidi için kullanılır; üretimde
    TEK kaynak ``ui.binance_tr_bot.klines``'tır (lazy import).
    """
    try:
        assert_symbol(symbol)
    except ValueError as exc:
        return _failure([str(exc)], symbol=str(symbol))

    cfg = _settings(settings)
    costs = _costs(cfg)
    frame = _fetch_klines(symbol, interval, limit, fetch_fn=fetch_fn)
    if frame is None or len(frame) < MIN_BARS:
        return _failure(
            [f"gerçek mum verisi yok/yetersiz ({0 if frame is None else len(frame)} bar)"],
            cost_model=costs,
        )

    atr_period = int(_number(_section(cfg, "indicators").get("atr_period"), ATR_PERIOD_DEFAULT)
                     or ATR_PERIOD_DEFAULT)
    atr = _atr_pct(frame, atr_period)
    gaps = _gap_candidates(cfg, atr, costs)
    limits = _layer_cap(cfg)
    layer_options = list(range(1, limits["max_layers"] + 1))

    folds = walk_forward_folds(
        len(frame), windows=windows, purge_bars=purge_bars,
        embargo_bars=embargo_bars, min_train=30, min_test=20,
    )
    if len(folds) < 2:
        return _failure(
            [f"walk-forward için en az 2 çakışmayan fold gerekli ({len(folds)} üretildi)"],
            cost_model=costs, rows=len(frame),
        )

    from ui import trial_ledger as ledger
    from ui.scientific import deflated_sharpe, pbo_cscv

    combos: list[dict[str, Any]] = []
    fold_meta: list[dict[str, Any]] = []
    for number, (tr_s, tr_e, te_s, te_e) in enumerate(folds, 1):
        fold_meta.append({
            "fold": number, "train": [tr_s, tr_e], "test": [te_s, te_e],
            "purge_bars": int(purge_bars), "embargo_bars": int(embargo_bars),
            "non_overlap": bool(tr_e + int(purge_bars) + int(embargo_bars) <= te_s),
        })

    for gap in gaps:
        for layers in layer_options:
            train_returns: list[float] = []
            test_returns: list[float] = []
            for tr_s, tr_e, te_s, te_e in folds:
                sim_kwargs = {"execution": execution,
                                  "maker_penetration_pct": maker_penetration_pct,
                                  "regime_gate": regime_gate, "recenter": recenter,
                                  "atr_gate": atr_gate}
                train_sim = simulate_grid(frame.iloc[tr_s:tr_e], gap, layers, costs, **sim_kwargs)
                test_sim = simulate_grid(frame.iloc[te_s:te_e], gap, layers, costs, **sim_kwargs)
                train_returns.extend(train_sim["returns"])
                test_returns.extend(test_sim["returns"])
            train_metrics = _metrics(train_returns)
            test_metrics = _metrics(test_returns)
            params = {"symbol": symbol, "interval": interval, "gap_pct": gap,
                      "layers": layers, "atr_pct": round(atr, 8) if atr else None,
                      "windows": int(windows), "purge_bars": int(purge_bars),
                      "embargo_bars": int(embargo_bars),
                      "execution": execution, "regime_gate": regime_gate,
                      "recenter": recenter, "atr_gate": atr_gate}
            status = ("completed" if test_metrics["net_expectancy_pct"] > 0
                      and test_metrics["trades"] > 0 else "discarded")
            if test_metrics["trades"] == 0 or train_metrics["trades"] == 0:
                status = "failed"
            try:
                ledger.record(
                    strategy="grid_research:BTC_TRY",
                    params=params,
                    metrics={
                        "net_expectancy": round(test_metrics["net_expectancy_pct"] / 100.0, 8),
                        "train_expectancy": round(train_metrics["net_expectancy_pct"] / 100.0, 8),
                        "trades": test_metrics["trades"],
                        "dsr": None, "pbo": None,
                        "max_drawdown_pct": test_metrics["max_drawdown_pct"],
                    },
                    status=status,
                    data_range={"symbol": symbol, "interval": interval,
                                "rows": len(frame), "folds": len(folds)},
                    cost_model=costs,
                    returns=test_returns,
                    path=str(ledger_path) if ledger_path is not None else None,
                )
            except Exception as exc:  # defter hatası araştırmayı sessizce geçirmez
                return _failure([f"trial_ledger kaydı başarısız: {type(exc).__name__}: {exc}"],
                                cost_model=costs, rows=len(frame))
            combos.append({
                "params": params,
                "status": status,
                "train_net_expectancy_pct": train_metrics["net_expectancy_pct"],
                "test_net_expectancy_pct": test_metrics["net_expectancy_pct"],
                "train_trades": train_metrics["trades"],
                "test_trades": test_metrics["trades"],
                "profit_factor": test_metrics["profit_factor"],
                "max_drawdown_pct": test_metrics["max_drawdown_pct"],
                "net_wins": test_metrics["net_wins"],
                "returns": test_returns,
            })

    series = [np.asarray(c["returns"], dtype=float) for c in combos if len(c["returns"]) >= 2]
    if len(series) >= 2:
        # Bailey & López de Prado (2014) + ML4T: N, seçim sürecinin TÜM
        # geçmişidir; yalnızca bu çalışmanın hayatta kalan denemeleri değil.
        # Oturumlar arası kalıcı defterdeki etkin N'i kullan (eksikse yerel N).
        try:
            ledger_n = ledger.effective_n_trials(path=ledger_path)
            raw_trials = [t for t in ledger.all_trials(path=ledger_path)
                          if str(t.get("strategy", "")) == "grid_research:BTC_TRY"]
            raw_n = len(raw_trials)
        except Exception:
            ledger_n, raw_n = len(series), len(series)
        # Uzman notu: korelasyon tabanlı etkin N ρ tahminine bağlıdır ve o da
        # overfit olabilir (Bailey/LdP ek A3). Bu yüzden cezayı GEVŞETMEK için
        # değil, en az HAM strateji denemesi kadarını ZORUNLU kılmak için kullan.
        n_trials = max(len(series), int(ledger_n or 0), int(raw_n or 0))
        dsr = deflated_sharpe(series, n_trials=n_trials)
        dsr["n_trials_effective"] = int(ledger_n or 0)
        dsr["n_trials_raw_strategy"] = int(raw_n or 0)
        dsr["n_trials_source"] = "trial_ledger: max(local, effective, raw BTC_TRY grid)"
    else:
        dsr = {"available": False, "reason": "DSR için en az 2 deneme gerekir"}
    pbo_series = [s for s in series if len(s) >= 12]
    if len(pbo_series) >= 5:
        pbo = pbo_cscv(pbo_series, slices=4)
    else:
        pbo = {"available": False,
               "reason": f"PBO için >=12 gözlemlı >=5 seri gerekli ({len(pbo_series)} var)"}

    # Seçim TRAIN beklentisine göre yapılır — test setinde parametre ayarlanmaz.
    def _key(combo: dict[str, Any]) -> tuple[float, int]:
        return (combo["train_net_expectancy_pct"], combo["test_trades"])

    best = max(combos, key=_key) if combos else None
    if best is None:
        return _failure(["hiçbir parametre kombinasyonu üretilemedi"],
                        cost_model=costs, rows=len(frame))
    contract = _build_contract(best, cfg, costs)
    validated = validate_contract(contract)

    edge = evaluate_edge({
        "test_net_expectancy_pct": best["test_net_expectancy_pct"],
        "dsr": dsr.get("dsr") if isinstance(dsr, dict) else None,
        "pbo": pbo.get("pbo") if isinstance(pbo, dict) else None,
        "trades": best["test_trades"],
        "costs_applied": costs["commission_pct"] > 0 or costs["spread_pct"] > 0
                         or costs["slippage_pct"] > 0,
        "walk_forward_verified": len(folds) >= 2
                                 and all(f["non_overlap"] for f in fold_meta),
    })

    # Meta Tur-7: fee-sonrası net, aynı dönemde HODL/nakit karşısında da sınanır.
    # Tutmayı yenemeyen strateji EDGE DEĞİLDİR (sahte +%0,3 kandırmacası engellenir).
    from ui import opportunity_cost as oc
    hodl_check = oc.from_frame(best["test_net_expectancy_pct"], frame,
                               costs_applied=True)
    if not hodl_check.get("ok") and edge["edge_found"]:
        edge["edge_found"] = False
        edge.setdefault("failed_reasons", []).extend(hodl_check.get("reasons", []))

    snapshot = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source": "ui.grid_research.research (Binance TR klines)",
        "symbol": symbol, "interval": interval, "rows": len(frame),
        "combinations": len(combos), "folds": fold_meta,
        "cost_model": costs, "atr_pct": round(atr, 8) if atr else None,
        "dsr": dsr, "pbo": pbo,
        "best_params": best["params"], "best_contract": contract,
        "train_net_expectancy_pct": best["train_net_expectancy_pct"],
        "test_net_expectancy_pct": best["test_net_expectancy_pct"],
        "test_profit_factor": best["profit_factor"],
        "max_drawdown_pct": best["max_drawdown_pct"],
        "test_trades": best["test_trades"],
        "edge": edge, "edge_found": edge["edge_found"],
        "hodl_check": hodl_check,
        "live_enabled": False, "growth_allowed": False,
    }
    if write_snapshot:
        _atomic_json(Path(SNAPSHOT_FILE), snapshot)

    return {
        "ok": True,
        "symbol": symbol,
        "combinations": combos,
        "combination_count": len(combos),
        "best_contract": validated,
        "train_net_expectancy_pct": best["train_net_expectancy_pct"],
        "test_net_expectancy_pct": best["test_net_expectancy_pct"],
        "profit_factor": best["profit_factor"],
        "max_drawdown_pct": best["max_drawdown_pct"],
        "dsr": dsr, "pbo": pbo,
        "edge_found": edge["edge_found"],
        "failed_reasons": edge["failed_reasons"],
        "edge": edge,
        "hodl_check": hodl_check,
        "folds": fold_meta,
        "cost_model": costs,
        "live_enabled": False,
        "growth_allowed": False,
        "snapshot": str(SNAPSHOT_FILE),
    }
