"""Deterministik sentetik BIST OHLCV fixture'ları (İNDİRME YOK).

Amaç:
  * tests/golden/THYAO_golden.csv dosyasını çevrimdışı, tekrarlanabilir biçimde
    üretmek (hafta sonu satırı YOK, >=220 bar). Golden seri TEK bir standart
    backtest çalıştırmasında AL (ENTRY), SAT (Sinyal), Stop-Loss, Take-Profit
    ve Son Gün (zorunlu kapanış) yollarının tamamını üretir.
  * Stop-Loss / Take-Profit / SAT sinyali yollarını saf pandas ile tetikleyen
    küçük senaryolar sağlamak — ağ veya gerçek borsa verisi kullanılmaz.

Tüm fonksiyonlar sabit tohum kullanır; aynı çağrı HER ZAMAN aynı DataFrame'i
döndürür. Üretim koduna import edilmez.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def bist_business_days(start: str = "2024-01-02", periods: int = 260) -> pd.DatetimeIndex:
    """BIST takvimi için hafta içi günler (Cumartesi/Pazar asla yok)."""
    return pd.bdate_range(start=start, periods=periods, freq="C")


def _base_frame(index: pd.DatetimeIndex, close: np.ndarray,
                volume: np.ndarray) -> pd.DataFrame:
    high = close * 1.012
    low = close * 0.988
    open_ = np.concatenate(([close[0]], close[:-1]))
    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume},
        index=index,
    )


def make_market_frame(periods: int = 260, seed: int = 7) -> pd.DataFrame:
    """THYAO benzeri, dalgalı ve rejim değiştiren fiyat serisi.

    Parametreler çevrimdışı olarak seçilmiştir: bu seri backtest'te
    AL (BUY) girişleri, Stop-Loss çıkışları ve bir SAT ("Sinyal") çıkışı
    üretir. Hafta sonu satırı yoktur.
    """
    rng = np.random.default_rng(seed)
    index = bist_business_days(periods=periods)
    t = np.arange(periods)
    cycle = np.sin(t / 6.4) * 0.009 + np.sin(t / 21.0 + 0.6) * 0.004
    drift = 0.0003 + 0.004 * np.sin(t / 55.0 + 2.75)
    noise = rng.normal(0.0, 0.0045, periods)
    log_ret = drift + cycle + noise
    close = 285.0 * np.exp(np.cumsum(log_ret))
    volume = 4_000_000.0 * (1.0 + 0.8 * np.maximum(np.diff(
        np.concatenate(([0.0], log_ret))), 0.0) / 0.01) + rng.normal(0, 60_000, periods)
    return _base_frame(index, close, np.maximum(volume, 100_000.0))


# ---------------------------------------------------------------------------
# GOLDEN SENARYO SERİSİ — tüm çıkış yolları TEK dosyada, ağ/indirme yok.
# ---------------------------------------------------------------------------

def _append_bars(frame: pd.DataFrame, closes: np.ndarray,
                 volumes: np.ndarray | None = None) -> pd.DataFrame:
    """Serinin sonuna BIST iş günleri (hafta içi) ekler; ilk barlar aynı kalır."""
    closes = np.asarray(closes, dtype=float)
    dates = pd.bdate_range(frame.index[-1] + pd.offsets.BDay(1), periods=len(closes))
    prev = float(frame["Close"].iloc[-1])
    opens = np.concatenate(([prev], closes[:-1]))
    if volumes is None:
        volumes = np.full(len(closes), 4_000_000.0)
    added = pd.DataFrame({
        "Open": opens,
        "High": np.maximum(opens, closes) * 1.012,
        "Low": np.minimum(opens, closes) * 0.988,
        "Close": closes,
        "Volume": np.asarray(volumes, dtype=float),
    }, index=dates)
    return pd.concat([frame, added])


def _buy_setup(frame: pd.DataFrame) -> pd.DataFrame:
    """Yükseliş → sert düşüş → hacimli toparlanma: deterministik AL sinyali.

    Sabit parametreler çevrimdışı olarak seçilmiştir: bu desen, trend yukarı
    döndükten sonra RSI/Bollinger/Stokastik aşırı satım ve MACD yukarı kesiş
    üretir; hacimli toparlanma OBV onayını verir. Sinyal motoru bunu AL olarak
    sınıflandırır ve backtest ertesi kapanışta pozisyon açar.
    """
    cur = float(frame["Close"].iloc[-1])
    closes: list[float] = []
    volumes: list[float] = []
    for _ in range(30):  # rally: Close > SMA50 > SMA200 (bullish trend)
        cur *= 1.002
        closes.append(cur)
        volumes.append(4_000_000.0)
    for _ in range(10):  # dip: aşırı satım göstergeleri
        cur *= 0.988
        closes.append(cur)
        volumes.append(4_000_000.0)
    for _ in range(5):  # hacimli toparlanma: AL sinyali
        cur *= 1.02
        closes.append(cur)
        volumes.append(12_000_000.0)
    return _append_bars(frame, closes, volumes)


def _take_profit_shock(frame: pd.DataFrame, periods: int = 5) -> pd.DataFrame:
    """Açık pozisyondan sonra hedefi (%10) aşan güçlü yükseliş."""
    entry = float(frame["Close"].iloc[-1])
    dates = pd.bdate_range(frame.index[-1] + pd.offsets.BDay(1), periods=periods)
    close = entry * np.linspace(1.03, 1.14, periods)
    shock = pd.DataFrame({
        "Open": np.concatenate(([entry], close[:-1])),
        "High": close * 1.03,
        "Low": close * 0.995,
        "Close": close,
        "Volume": np.full(periods, 4_000_000.0),
    }, index=dates)
    return pd.concat([frame, shock])


def _flat_tail(frame: pd.DataFrame, periods: int = 40) -> pd.DataFrame:
    """Stop/hedef arasında kalan düz seyir — pozisyon son güne taşınır."""
    entry = float(frame["Close"].iloc[-1])
    close = entry * (1.0 + 0.001 * np.sin(np.arange(periods) * 0.7))
    return _append_bars(frame, close)


def make_golden_frame(periods: int = 260, seed: int = 7) -> pd.DataFrame:
    """Tek seferde AL/SAT/stop/TP/zorunlu kapanış üreten deterministik seri.

    İlk 260 bar ``make_market_frame`` ile birebir aynıdır (mevcut sinyal/gap
    senaryoları bozulmaz); ardından sırasıyla AL→Stop, AL→Take-Profit ve
    AL→Son Gün desenleri eklenir. Hafta sonu satırı yoktur, tohum sabittir.
    """
    frame = make_market_frame(periods=periods, seed=seed)
    frame = _buy_setup(frame)
    frame = _take_profit_shock(frame)
    frame = _buy_setup(frame)
    frame = _flat_tail(frame)
    return frame


# Piyasa serisinde ilk AL sinyali 89. barda üretilir; işlem 90. barda girilir.
# 0..91 bardını koruyup sonrasını şoklayarak stop/TP yollarını izole ederiz.
_ENTRY_SIGNAL_BAR = 89
_ENTRY_EXEC_BAR = _ENTRY_SIGNAL_BAR + 1


def _shock_frame(kind: str, periods: int = 12) -> pd.DataFrame:
    base = make_market_frame().iloc[:_ENTRY_EXEC_BAR + 2].copy()
    entry = float(base["Close"].iloc[_ENTRY_EXEC_BAR])
    future = pd.bdate_range(base.index[-1] + pd.offsets.BDay(1), periods=periods)
    if kind == "stop":
        close = np.linspace(entry * 0.94, entry * 0.80, periods)
        high, low = close * 1.001, close * 0.94
    elif kind == "take_profit":
        close = np.linspace(entry * 1.02, entry * 1.20, periods)
        high, low = close * 1.05, close * 0.999
    else:
        raise ValueError(f"bilinmeyen senaryo: {kind}")
    shock = pd.DataFrame({
        "Open": close, "High": high, "Low": low, "Close": close,
        "Volume": np.full(periods, 2_000_000.0),
    }, index=future)
    return pd.concat([base, shock])


def make_stop_frame() -> pd.DataFrame:
    """Açık pozisyonun ardından sert düşüş → Stop-Loss tetikler."""
    return _shock_frame("stop")


def make_take_profit_frame() -> pd.DataFrame:
    """Açık pozisyonun ardından güçlü yükseliş → Take-Profit tetikler."""
    return _shock_frame("take_profit")


def make_sell_frame() -> pd.DataFrame:
    """SAT ("Sinyal") çıkışı üreten piyasa serisi (golden ile aynı kaynak)."""
    return make_market_frame()


def make_gap_stop_frame() -> pd.DataFrame:
    """Açık long pozisyondan sonra stop'u AŞAĞI boşlukla geçen bar.

    İlk 92 bar normal piyasa serisidir (giriş 90. barda dolulur). 92. barın
    ``Open`` değeri giriş kapanışının ~%85'i kadar aşağıdır — stop seviyesi
    bunun üstünde kaldığı için gerçekçi dolum ``min(stop, open) = open`` olur.
    Ağ/gerçek veri kullanılmaz.
    """
    base = make_market_frame().iloc[:_ENTRY_EXEC_BAR + 2].copy()
    entry_close = float(base["Close"].iloc[_ENTRY_EXEC_BAR])
    periods = 3
    future = pd.bdate_range(base.index[-1] + pd.offsets.BDay(1), periods=periods)
    open_price = entry_close * 0.85  # stop (~%95) seviyesinin çok altında
    shock = pd.DataFrame({
        "Open": [open_price] * periods,
        "High": [open_price * 1.001] * periods,
        "Low": [open_price * 0.98] * periods,
        "Close": [open_price] * periods,
        "Volume": [2_000_000.0] * periods,
    }, index=future)
    return pd.concat([base, shock])


def enriched(frame: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Gösterge + cross bayrakları ekler (backtest/live ile aynı yol)."""
    from borsa_bot.indicators import add_cross_flags, compute_indicators

    return add_cross_flags(compute_indicators(frame, cfg))


def write_golden(path: str | Any, periods: int = 260, seed: int = 7) -> pd.DataFrame:
    """Golden CSV'yi deterministik olarak yeniden üretir ve yazar."""
    frame = make_golden_frame(periods=periods, seed=seed)
    frame.to_csv(path)
    return frame
