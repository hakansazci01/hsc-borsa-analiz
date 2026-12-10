"""
Veri katmanı: Yahoo Finance / borsapy OHLCV indirme, doğrulama ve önbellekleme.

Her döndürülen DataFrame'in `attrs` alanında kaynak etiketi vardır:
  - source: "yfinance" | "borsapy"
  - adjusted: fiyat serisinin ajuste edilip edilmediği
  - fetched_at: verinin alındığı an (UTC ISO-8601)

Yedek kaynak (borsapy) kullanıldığında yapılandırılmış bir log satırı yazılır;
önbellek anahtarı kaynağı içerir, böylece iki kaynak birbirinin yerine geçmez.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pandas as pd
import yfinance as yf

from borsa_bot.config import BASE_DIR, Config

if TYPE_CHECKING:
    from pathlib import Path

logger = logging.getLogger(__name__)


# Önbellek daima proje köküne göre çözümlenir; CWD'ye göre olsaydı farklı
# dizinlerden çalıştırıldığında aynı sembol farklı dosyalara yazılırdı.
CACHE_DIR = BASE_DIR / ".cache"
NEEDED_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
SOURCES = ("yfinance", "borsapy")


def _cache_path(
    symbol: str, period: str, interval: str, auto_adjust: bool, source: str = "yfinance"
) -> Path:
    safe = symbol.replace(".", "_").replace("/", "_")
    name = f"{safe}_{period}_{interval}_{source}"  # kaynak anahtara dahil
    if not auto_adjust:
        name += "_raw"  # varsayılan (adjust=True) eski dosya adını korur
    return CACHE_DIR / f"{name}.csv"


def _legacy_cache_path(symbol: str, period: str, interval: str, auto_adjust: bool) -> Path:
    """Kaynak etiketi eklenmeden önceki dosya adı (salt okuma uyumluluğu)."""
    safe = symbol.replace(".", "_").replace("/", "_")
    name = f"{safe}_{period}_{interval}"
    if not auto_adjust:
        name += "_raw"
    return CACHE_DIR / f"{name}.csv"


def _clean(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    """Hem indirilen hem önbellekten okunan veri için ortak doğrulama."""
    # Sütun kontrolü dropna'dan ÖNCE yapılmalı: 'Close' hiç yoksa dropna
    # KeyError fırlatır ve kullanıcıya anlaşılır hata mesajı gösterilmez.
    if "Close" not in df.columns:
        raise ValueError(f"{symbol}: 'Close' sutunu yok — OHLCV verisi bekleniyor.")
    missing = [column for column in NEEDED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"{symbol}: eksik sutunlar: {missing}")
    cleaned = df.dropna(subset=["Close"])
    if cleaned.empty:
        raise ValueError(f"{symbol}: gecerli kapanis (Close) verisi bulunamadi.")
    return cleaned[NEEDED_COLUMNS].sort_index()


def _validate_ohlc(df: pd.DataFrame, symbol: str) -> None:
    """OHLC invariantleri: pozitif fiyatlar, Low <= Open/Close <= High."""
    o, h, low, c = (pd.to_numeric(df[k], errors="coerce") for k in ("Open", "High", "Low", "Close"))
    v = pd.to_numeric(df["Volume"], errors="coerce")
    ok = (o > 0) & (h > 0) & (low > 0) & (c > 0) & (h >= o) & (h >= c) & (h >= low) & (low <= o) & (low <= c) & (v >= 0)
    bad = int((~ok).sum())
    if bad:
        raise ValueError(
            f"{symbol}: OHLC invariant ihlali — {bad}/{len(df)} satır "
            "(fiyat > 0, Low <= Open/Close <= High, Volume >= 0 bekleniyor)."
        )


def _stamp(df: pd.DataFrame, source: str, adjusted: bool, fetched_at: str) -> pd.DataFrame:
    """Kaynak metadata'sını DataFrame.attrs içine kopyalanmış olarak koyar."""
    if source not in SOURCES:
        raise ValueError(f"bilinmeyen veri kaynağı: {source}")
    out = df.copy()
    out.attrs.update({
        "source": source,
        "adjusted": bool(adjusted),
        "fetched_at": fetched_at,
    })
    return out


def _log_fallback(symbol: str, reason: str, adjusted: bool, period: str, interval: str) -> None:
    """Yedek kaynak kullanımı — yapılandırılmış, anahtar içermeyen log satırı."""
    payload = {
        "event": "data_source_fallback",
        "symbol": symbol,
        "from": "yfinance",
        "to": "borsapy",
        "reason": reason,
        "adjusted": bool(adjusted),
        "period": period,
        "interval": interval,
    }
    logger.warning("DATA_SOURCE %s", json.dumps(payload, ensure_ascii=False, sort_keys=True))


def fetch(
    symbol: str,
    cfg: Config,
    period: str | None = None,
    interval: str | None = None,
) -> pd.DataFrame:
    """
    Bir sembol için OHLCV verisini döndürür.

    - Önbellek açıksa ve dosya varsa CSV'den okur; kaynak etiketi DataFrame'de taşınır.
    - Önbellek anahtarı auto_adjust SEÇİMİNİ ve KAYNAĞI içerir.
    - Yahoo boş döndürürse (BIST `.IS`) borsapy yedeği devreye girer ve loglanır.
    - OHLC invariantleri dönüşten ÖNCE doğrulanır; bozuk veri asla döndürülmez.
    """
    data_cfg = cfg.data
    period = period or data_cfg.get("period", "2y")
    interval = interval or data_cfg.get("interval", "1d")
    auto_adjust = bool(data_cfg.get("auto_adjust", True))
    use_cache = bool(data_cfg.get("use_cache", True))

    source = "yfinance"
    cache_file = _cache_path(symbol, period, interval, auto_adjust, source)
    legacy = _legacy_cache_path(symbol, period, interval, auto_adjust)

    if use_cache:
        # Disk önbelleği bayatsa yok say: "anlık yenile" gerçekten yeni veri çeksin.
        for candidate in (cache_file, legacy):
            if not candidate.exists():
                continue
            age_minutes = (time.time() - candidate.stat().st_mtime) / 60
            if age_minutes > 15:
                continue
            cached = pd.read_csv(candidate, index_col=0, parse_dates=True)
            if cached.empty:
                continue
            frame = _clean(cached, symbol)
            _validate_ohlc(frame, symbol)
            fetched_at = datetime.fromtimestamp(candidate.stat().st_mtime, tz=UTC).isoformat()
            return _stamp(frame, source, auto_adjust, fetched_at)

    primary_error = ""
    try:
        df = yf.Ticker(symbol).history(
            period=period, interval=interval, auto_adjust=auto_adjust
        )
    except Exception as exc:
        df = None
        primary_error = type(exc).__name__  # mesajda anahtar/URL sızmasın

    adjusted = auto_adjust
    if (df is None or df.empty) and str(symbol).upper().endswith(".IS"):
        # BIST yedek kaynak: Yahoo bazı .IS sembolleri için info döndürüp history
        # boş döndürebiliyor. borsapy aynı hisseyi KAP/TradingView'den sağlar.
        reason = primary_error or "empty_primary"
        try:
            import borsapy as bp

            code = str(symbol).upper()[:-3]
            ticker = bp.Ticker(code)
            try:
                alt = ticker.history(period=period, interval=interval, auto_adjust=auto_adjust)
            except TypeError:
                # Eski borsapy sürümleri auto_adjust kabul etmez: raw varsay.
                alt = ticker.history(period=period, interval=interval)
                adjusted = False
                reason += "+legacy_borsapy_raw"
            if alt is not None and not alt.empty:
                df = _clean(alt, symbol)
                source = "borsapy"
            else:
                reason += "+empty_fallback"
                df = None
        except Exception as exc:
            reason += "+fallback_" + type(exc).__name__
            df = None
        _log_fallback(symbol, reason, adjusted, period, interval)

    if df is None or df.empty:
        raise ValueError(f"{symbol}: veri indirilemedi (bos dondu).")

    df = _clean(df, symbol)
    _validate_ohlc(df, symbol)
    if use_cache:
        CACHE_DIR.mkdir(exist_ok=True)
        df.to_csv(_cache_path(symbol, period, interval, auto_adjust, source))
    fetched_at = datetime.now(UTC).isoformat()
    return _stamp(df, source, adjusted, fetched_at)
