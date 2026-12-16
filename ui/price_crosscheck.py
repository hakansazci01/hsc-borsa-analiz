"""İKİNCİ FİYAT KAYNAĞI ÇAPRAZ DOĞRULAMA — Meta ::DEV26 + Gemini.

Birincil kaynak (tr_candles / borsapy) ile ikincil salt-okunur ticker
karşılaştırılır; sapma uyarısı üretir. Ağ YALNIZCA OKUMA, anahtar YOK,
emir YOK, NO-GO korunur.

İkincil kaynak sırası: Bybit spot ticker (USDT × USD/TRY kuru) →
Binance TR ticker. Böylece çapraz doğrulama aynı borsa içinde değil,
iki ayrı borsada gerçekleşir (anahtar gerektirmez, salt okunur).
"""
from __future__ import annotations

import json
import math
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ui import tr_candles

DEFAULT_BASE = "https://www.binance.tr"
BYBIT_BASE = "https://api.bybit.com"
OK_PCT = 0.5
WARN_PCT = 2.0
Getter = Callable[[str], dict[str, Any]]


def _last_close(symbol: str, interval: str = "1m") -> float | None:
    frame = tr_candles.fetch(symbol, interval, 5)
    if frame is None or getattr(frame, "empty", True):
        return None
    vals = [float(v) for v in frame["Close"].tolist()[-5:]
            if isinstance(v, (int, float)) and math.isfinite(float(v))]
    return vals[-1] if vals else None


def secondary_price(symbol: str, *, getter: Getter | None = None,
                    base_url: str = DEFAULT_BASE) -> float | None:
    ticker = str(symbol).upper().replace("-", "").replace("_", "")
    url = f"{base_url.rstrip('/')}/api/v3/ticker/price?symbol={ticker}"
    get = getter or (lambda u: json.loads(
        urllib.request.urlopen(u, timeout=5).read().decode("utf-8")))
    try:
        data = get(url)
        price = float(data.get("price", 0))
        return price if math.isfinite(price) and price > 0 else None
    except Exception:
        return None  # fail-closed


def _parse_bybit_ticker(data: Any) -> float | None:
    """Bybit v5 ticker gövdesinden son fiyatı (USDT) ayıklar."""
    try:
        rows = ((data or {}).get("result") or {}).get("list") or []
        if not rows:
            return None
        row = rows[0] if isinstance(rows[0], dict) else {}
        price = float(row.get("lastPrice") or row.get("last_price")
                      or row.get("price") or 0)
        return price if math.isfinite(price) and price > 0 else None
    except (TypeError, ValueError, AttributeError):
        return None


def _usdtry_rate() -> float | None:
    try:
        from ui import bnb_public_data

        rate = float(bnb_public_data.usdtry() or 0)
        return rate if math.isfinite(rate) and rate > 0 else None
    except Exception:
        return None


def bybit_price_try(symbol: str, *, getter: Getter | None = None,
                    rate_getter: Callable[[], float | None] | None = None,
                    base_url: str = BYBIT_BASE) -> float | None:
    """Bybit spot USDT fiyatını USD/TRY ile TRY'ye çevirir (salt okunur)."""
    sym = str(symbol).upper().replace("-", "")
    usdt_sym = (sym[:-4] + "USDT" if sym.endswith("_TRY")
                else sym if sym.endswith("USDT") else sym + "USDT")
    url = (f"{base_url.rstrip('/')}/v5/market/tickers"
           f"?category=spot&symbol={usdt_sym}")
    get = getter or (lambda u: json.loads(
        urllib.request.urlopen(u, timeout=5).read().decode("utf-8")))
    try:
        usdt = _parse_bybit_ticker(get(url))
    except Exception:
        return None
    if usdt is None:
        return None
    rate = rate_getter() if rate_getter is not None else _usdtry_rate()
    if rate is None or not math.isfinite(float(rate)) or float(rate) <= 0:
        return None
    return usdt * float(rate)


def crosscheck(symbol: str = "BTC_TRY", *, interval: str = "1m",
               getter: Getter | None = None,
               primary: Callable[[str, str], float | None] | None = None,
               rate_getter: Callable[[], float | None] | None = None
               ) -> dict[str, Any]:
    p = (primary or _last_close)(symbol, interval)
    if p is not None:
        from ui import data_freshness as fresh
        fresh.mark_verified(symbol, note="crosscheck")  # ::DEV27
    bybit_try = bybit_price_try(symbol, getter=getter, rate_getter=rate_getter)
    okx_try = None
    if bybit_try is None:
        # Üçüncü kaynak: OKX herkese açık ticker (anahtarsız) × USD/TRY.
        try:
            from ui import borsa_adapter, quote_currency

            a = quote_currency.ayristir(symbol)
            if a["quote"] == "TRY" and a["base"]:
                r = borsa_adapter.fiyat(f"{a['base']}USDT", "okx", getter=getter)
                kur = (rate_getter() if rate_getter is not None else _usdtry_rate())
                if r.get("ok") and kur and float(kur) > 0:
                    okx_try = float(r["fiyat"]) * float(kur)
        except Exception:
            okx_try = None
    if bybit_try is not None:
        s, kaynak, bnx = bybit_try, "bybit", None
    elif okx_try is not None:
        s, kaynak, bnx = okx_try, "okx", None
    else:
        bnx = secondary_price(symbol, getter=getter)
        s, kaynak = bnx, "binance_tr"
    if p is None or s is None:
        status, deviation = "VERI_YOK", None
    else:
        deviation = round(abs(float(p) - float(s)) / float(p) * 100.0, 4)
        status = "OK" if deviation < OK_PCT else (
            "UYARI" if deviation < WARN_PCT else "SAPMA")
    return {"ok": status != "VERI_YOK", "verdict": "NO-GO",
            "symbol": str(symbol).upper(), "status": status,
            "primary": p, "secondary": s, "secondary_source": kaynak,
            "bybit": bybit_try, "okx": okx_try, "binance_tr": bnx,
            "deviation_pct": deviation,
            "thresholds": {"ok_pct": OK_PCT, "warn_pct": WARN_PCT},
            "live_allowed": False,
            "reason": "çapraz doğrulama kanıttır, GO kanıtı değildir"}


def audit() -> dict[str, Any]:
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "sources": 4,
            "feeds": ["binance_tr_candles", "bybit_ticker", "okx_ticker",
                      "binance_tr_ticker"]}


# ---- A.5: config eşiği + giriş kapısı (iki mevcut kaynak) ----------------
CONFIG = Path(__file__).resolve().parent.parent / "config.yaml"
GIRIS_ESIK_PCT = 2.0


def esik_oku(config_path: Path | str | None = None) -> float:
    """config.yaml ``guards.fiyat_fark_esigi_pct`` (varsayılan %2)."""
    try:
        import yaml

        p = Path(config_path) if config_path is not None else CONFIG
        veri = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        ham = ((veri.get("guards") or {}).get("fiyat_fark_esigi_pct")
               if isinstance(veri, dict) else None)
        x = float(ham)
        if not math.isfinite(x) or x <= 0:
            return GIRIS_ESIK_PCT
        return x
    except Exception:
        return GIRIS_ESIK_PCT


def giris_kapisi(symbol: str, *, primary: float | None,
                 secondary: float | None, esik_pct: float | None = None,
                 config_path: Path | str | None = None) -> dict[str, Any]:
    """İki fiyat kaynağını karşılaştır; eşik üstünde GİRİŞ YOK + uyarı.

    Kaynaklardan biri yok/geçersizse ``durum='karsilastirilamadi'`` döner;
    bu durum yalnız uyarıdır, girişi eşik aşımı gibi engellemez.
    """
    esik = esik_oku(config_path) if esik_pct is None else float(esik_pct)
    p, s = primary, secondary
    try:
        p_f = float(p) if p is not None else 0.0
        s_f = float(s) if s is not None else 0.0
    except (TypeError, ValueError):
        p_f = s_f = 0.0
    if not (math.isfinite(p_f) and p_f > 0 and math.isfinite(s_f) and s_f > 0):
        return {"symbol": str(symbol).upper(), "giris_ok": True,
                "durum": "karsilastirilamadi", "fark_pct": None,
                "esik_pct": esik,
                "uyari": "Fiyat kaynağı yok — karşılaştırılamadı."}
    fark = round(abs(p_f - s_f) / ((p_f + s_f) / 2.0) * 100.0, 4)
    if fark > esik:
        return {"symbol": str(symbol).upper(), "giris_ok": False,
                "durum": "fark_asimi", "fark_pct": fark, "esik_pct": esik,
                "uyari": (f"Fiyat kaynakları arasında %{fark:.2f} fark "
                          f"(%{esik:.2f} eşiği) — giriş yok.")}
    return {"symbol": str(symbol).upper(), "giris_ok": True,
            "durum": "uyumlu", "fark_pct": fark, "esik_pct": esik, "uyari": ""}


def giris_denetimi(symbol: str, *, primary_fn: Callable[[str], float | None] | None = None,
                   secondary_fn: Callable[[str], float | None] | None = None,
                   esik_pct: float | None = None,
                   config_path: Path | str | None = None) -> dict[str, Any]:
    """İki MEVCUT kaynağı çağır: tr_scalper.price + sembol_katalogu.guncel_fiyat."""
    if primary_fn is None:
        try:
            from ui import tr_scalper
            primary_fn = lambda s: tr_scalper.price(s)  # noqa: E731
        except Exception:
            primary_fn = None
    if secondary_fn is None:
        try:
            from ui import sembol_katalogu
            secondary_fn = lambda s: (sembol_katalogu.guncel_fiyat(s) or {}).get("fiyat")  # noqa: E731
        except Exception:
            secondary_fn = None
    p = s = None
    try:
        if primary_fn is not None:
            p = primary_fn(symbol)
    except Exception:
        p = None
    try:
        if secondary_fn is not None:
            s = secondary_fn(symbol)
    except Exception:
        s = None
    return giris_kapisi(symbol, primary=p, secondary=s, esik_pct=esik_pct,
                        config_path=config_path)
