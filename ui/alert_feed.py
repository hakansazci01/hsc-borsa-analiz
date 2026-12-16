"""::DEV106 — çok sembollü, zaman bütçeli, fail-closed alarm fiyatı.

Araştırma (TradingView toplu alarmı + sistem tasarımı örnekleri):
izleme listesindeki HER sembol bağımsız değerlendirilir; sıcak semboller
için backpressure uygulanır; eşik geçişi tek sefer bildirilir.

Kritik düzeltme: global WS fiyatı hangi sembole ait olduğunu taşımadığı
için eşleştirmede KULLANILMAZ (DEV105'teki sembol/fiyat yanlış ataması).
Bunun yerine bekleyen alarmı olan her sembol için sembol başına REST
fiyatı alınır; toplam zaman bütçesi aşılınca durulur (fragment bloke olmaz).
Gerçek emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import math
import time
from typing import Any

from ui import binance_tr_bot, watch_alerts

MAX_SYMBOLS = 6
TIME_BUDGET_SEC = 9.0
FAILURE_COOLDOWN_SEC = 300.0  # 429/boş veri sonrası 5 dk sessiz kal (limiti zorlama)
_now = time.monotonic  # testlerde izole edilebilir saat
_failures: dict[str, float] = {}  # sembol -> tekrar deneme zamanı


# ::DEV164 — sağlık sayaçları kullanıcı bazlı (birinin hatası diğerini etkilemez).
_stats: dict[str, dict[str, Any]] = {}


def _stat_row(user: Any = None) -> dict[str, Any]:
    key = str(user or "anon")
    if key not in _stats:
        _stats[key] = {"checked": 0, "ok": 0, "failed": 0,
                       "last_ok": 0.0, "last_fail": 0.0}
    return _stats[key]
# ::DEV135 — aynı kullanıcının açık birden çok sekmesi aynı fiyatı tekrar çekmesin.
_price_cache: dict[str, tuple[float, dict[str, float]]] = {}
PRICE_CACHE_SEC = 50.0
_stock_config: Any = None


def _stock_cfg() -> Any:
    """borsa_bot.data.fetch zorunlu Config argümanı — tek kez oluşturulur."""
    global _stock_config
    if _stock_config is None:
        from borsa_bot.config import Config

        _stock_config = Config()
    return _stock_config


def price_for(symbol: str) -> float | None:
    """::DEV109 — sembolün türüne göre DOĞRU fiyat kaynağı.

    Kripto (BTC_TRY vb.) → Binance TR mum kapanışı; hisse (THYAO.IS, AAPL)
    → ücretsiz yfinance günlük kapanış. API anahtarı YOK, emir YOK.
    """
    sym = str(symbol or "").strip().upper()
    from ui import tr_scalper

    if sym in set(tr_scalper.SYMBOLS) or sym.endswith("_TRY"):
        return binance_tr_bot.ticker_price(sym)

    from borsa_bot import data as stock_data

    cfg = _stock_cfg()
    candidates = [sym] if "." in sym else [sym, sym + ".IS"]
    for candidate in candidates:
        try:
            frame = stock_data.fetch(candidate, cfg, period="5d", interval="1d")
        except Exception:
            continue
        if frame is None or getattr(frame, "empty", True):
            continue
        try:
            value = float(frame["Close"].iloc[-1])
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        if math.isfinite(value) and value > 0:
            return value
    # BIST yedeği: yfinance sembolü bulamazsa borsapy (gerçek veri) denenir.
    try:
        import borsapy as bp

        frame = bp.Ticker(sym.split(".")[0]).history(period="5d", interval="1d")
        if frame is not None and not getattr(frame, "empty", True):
            value = float(frame["Close"].iloc[-1])
            if math.isfinite(value) and value > 0:
                return value
    except Exception:
        pass
    return None


def pending_symbols(user: Any, limit: int = MAX_SYMBOLS) -> list[str]:
    """Tetiklenmemiş alarmların farklı sembolleri (kullanıcıya özel)."""
    rows = watch_alerts.snapshot(user).get("alerts", [])
    out: list[str] = []
    for alert in rows:
        if alert.get("triggered"):
            continue
        sym = str(alert.get("symbol") or "").strip().upper()
        if sym and sym not in out:
            out.append(sym)
    return out[:max(1, min(int(limit), MAX_SYMBOLS))]


def price_map(user: Any, budget_sec: float = TIME_BUDGET_SEC,
              max_symbols: int = MAX_SYMBOLS) -> dict[str, float]:
    """Bekleyen alarmlar için sembol→fiyat haritası (fail-closed).

    - WS fiyatı bilinmeyen sembole atanmaz; sembol başına REST kullanılır.
    - Toplam zaman bütçesi aşılınca döngü durur (backpressure).
    - None / 0 / negatif / NaN fiyatlar atlanır; boş harita = alarm yok.
    """
    # ::DEV135/139 — önbellek anahtarı bekleyen sembolleri de içerir;
    # yeni alarm eklenince eski fiyat haritası kullanılmaz.
    syms = pending_symbols(user, max_symbols)
    stat = _stat_row(user)
    key = f"{user}|{','.join(syms)}"
    cached = _price_cache.get(key)
    if cached and (time.monotonic() - cached[0]) < PRICE_CACHE_SEC:
        return dict(cached[1])

    deadline = _now() + max(0.0, float(budget_sec))
    prices: dict[str, float] = {}
    for sym in syms:
        current = _now()
        if current >= deadline:
            break
        # 429 kaynak/IP bazlıdır; soğuma bilinçli olarak GLOBAL tutulur.
        if current < _failures.get(sym, 0.0):  # 429 sonrası soğuma
            continue
        try:
            # Ölü /open/v1/ticker/price (404) yerine doğrudan mum kapanışı;
            # hisse sembolleri için ücretsiz yfinance günlük kapanış (DEV109).
            value = float(price_for(sym))
        except Exception:
            value = float("nan")
        if math.isfinite(value) and value > 0:
            _failures.pop(sym, None)
            prices[sym] = value
            stat["ok"] += 1
            stat["last_ok"] = _now()
        else:
            _failures[sym] = current + FAILURE_COOLDOWN_SEC
            stat["failed"] += 1
            stat["last_fail"] = _now()
        stat["checked"] += 1
    _price_cache[key] = (time.monotonic(), dict(prices))
    return prices


def health(user: Any = None) -> dict[str, Any]:
    """::DEV111/164 — kullanıcıya sade Türkçe durum üretir (teknik detay yok).

    Kullanıcı verilmezse tüm kullanıcıların toplamı döner (denetim amaçlı).
    """
    if user is None:
        row: dict[str, Any] = {"checked": 0, "ok": 0, "failed": 0,
                               "last_ok": 0.0, "last_fail": 0.0}
        for part in _stats.values():
            for key in ("checked", "ok", "failed"):
                row[key] += int(part.get(key, 0))
            for key in ("last_ok", "last_fail"):
                row[key] = max(float(row[key]), float(part.get(key, 0.0)))
    else:
        row = _stat_row(user)
    checked = int(row["checked"])
    if not checked:
        message = "Alarm kontrolü henüz çalışmadı."
    elif float(row["last_fail"]) > float(row["last_ok"]):
        message = ("Fiyat kaynağı şu an yanıt vermiyor; alarmlar geçici olarak "
                   "bekletiliyor. Uygulama sizi yanıltacak haber üretmez.")
    else:
        last = float(row["last_ok"] or 0)
        when = time.strftime("%H:%M", time.localtime(last)) if last else "—"
        message = (f"Alarm kontrolü çalışıyor — {checked} sembol, "
                   f"son kontrol {when}.")
    return {
        "ok": True, "checked": checked, "success": int(row["ok"]),
        "failed": int(row["failed"]),
        "degraded": checked > 0 and float(row["last_fail"]) > float(row["last_ok"]),
        "message": message, "live_allowed": False,
    }
