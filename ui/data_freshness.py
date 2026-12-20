"""VERİ TAZELİĞİ ALARMI — Meta ::DEV27 + Gemini.

Fiyat akışı bayatsa TÜM kanıtlar 'bayat' işaretlenir; taze sanılan bayat
kanıt yanlış karara yol açmaz. Salt okunur, emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth

LEDGER = Path(auth.USERS_DIR) / "feed_verified.json"
MAX_AGE_SEC = 300.0


def mark_verified(symbol: str = "BTC_TRY", *, now: float | None = None,
                  note: str = "") -> dict[str, Any]:
    """Başarılı fiyat okumasında doğrulama zamanını kaydeder."""
    p = Path(LEDGER)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"symbol": str(symbol).upper(),
           "verified_at": float(now if now is not None else time.time()),
           "note": str(note)[:120], "live_allowed": False}
    p.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, **rec}


def last_verified() -> float | None:
    p = Path(LEDGER)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        ts = float(data.get("verified_at", 0))
        return ts if ts > 0 else None
    except (ValueError, TypeError, OSError):
        return None


def check(*, verified_at: float | None = None, now: float | None = None,
          max_age_sec: float = MAX_AGE_SEC,
          symbol: str = "BTC_TRY") -> dict[str, Any]:
    ts = float(now if now is not None else time.time())
    born = verified_at if verified_at is not None else last_verified()
    age = None if born is None else max(0.0, ts - float(born))
    stale = age is None or age > float(max_age_sec)
    return {"ok": not stale, "verdict": "NO-GO", "live_allowed": False,
            "symbol": str(symbol).upper(), "stale": stale,
            "age_sec": None if age is None else round(age, 2),
            "max_age_sec": float(max_age_sec),
            "evidence": "BAYAT" if stale else "TAZE",
            "reason": ("bayat fiyatla üretilen kanıt geçersiz sayılır")}


def snapshot(symbol: str = "BTC_TRY", interval: str = "15m") -> dict[str, Any]:
    """Uyumluluk API'si — trust_gate / akilli_panel'in beklediği yapı.

    Fail-closed: veri yoksa info boş döner, güven kapısı AL/SAT'ı bastırır.
    """
    info: dict[str, Any] = {}
    source = "—"
    try:
        from ui import tr_candles
        frame = tr_candles.fetch(str(symbol).upper(), interval, 30)
        if frame is not None and not getattr(frame, "empty", True):
            closes = [float(v) for v in frame["Close"].tolist()
                      if isinstance(v, (int, float))]
            if closes:
                price = closes[-1]
                prev = closes[-2] if len(closes) > 1 else price
                info = {"price": price,
                        "change_pct": round((price - prev) / prev * 100.0, 4)
                        if prev else None,
                        "bid": None, "ask": None,
                        "quote_time": str(frame.index[-1]) if hasattr(frame, "index") else None}
                source = str(getattr(frame, "attrs", {}).get("source") or "borsapy")
    except Exception:
        info = {}
    fresh = check(symbol=symbol)
    age_sec = None
    try:
        from ui.trust_gate import age_minutes as _age_minutes

        _age = _age_minutes(info.get("quote_time"))
        age_sec = None if _age is None else round(_age * 60.0, 2)
    except Exception:
        age_sec = None
    bayat = bool(fresh["stale"] or age_sec is None or age_sec > MAX_AGE_SEC)
    return {"ok": bool(info), "symbol": str(symbol).upper(),
            "info": info, "quote_source": source,
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "age_sec": age_sec, "stale": bayat,
            "evidence": "BAYAT" if bayat else "TAZE",
            "verdict": "NO-GO", "live_allowed": False}


def freshness_badges(symbol: str = "BTC_TRY", snap: dict[str, Any] | None = None) -> dict[str, Any]:
    """Uyumluluk API'si — akilli_panel'deki rozet satırını çizer."""
    import streamlit as st

    c = check(symbol=symbol)
    if snap is not None and snap.get("age_sec") is not None:
        c = {**c, "age_sec": snap.get("age_sec"),
             "stale": bool(c["stale"] or snap.get("stale")),
             "evidence": "BAYAT" if (c["stale"] or snap.get("stale")) else "TAZE"}
    if c["stale"]:
        yas = "—" if c["age_sec"] is None else f"{c['age_sec']} sn"
        st.warning(f"{symbol}: veri BAYAT (yaş {yas}) — kanıtlar geçersiz, NO-GO")
    else:
        st.caption(f"{symbol}: veri TAZE ({c['age_sec']} sn) · NO-GO")
    return c


def audit() -> dict[str, Any]:
    c = check()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "stale": c["stale"], "evidence": c["evidence"],
            "live_allowed": False}


# --- DEV81: zaman dilimine göre tazelik + üstel geri çekilme -----------------
# Araştırma (2026): yfinance hisse verisi ~15 dk gecikmeli; sık sorgu ban riski.
# Kural: önbellek + ENDEKSSEL geri çekilme + üst sınır (retry storm yok).
MAX_AGE_BY_TF: dict[str, float] = {
    "1m": 120.0, "5m": 300.0, "15m": 900.0, "30m": 1800.0,
    "1h": 3600.0, "4h": 14400.0, "1d": 172800.0,
}
MAX_RETRY_DELAY = 30.0


def check_timeframe(interval: str, age_sec: float | None) -> dict[str, Any]:
    """Zaman dilimine göre bayat/taze kararı (fail-closed)."""
    tf = str(interval or "15m").strip().lower()
    known = tf in MAX_AGE_BY_TF
    limit = float(MAX_AGE_BY_TF.get(tf, MAX_AGE_BY_TF["15m"]))
    age = None if age_sec is None else max(0.0, float(age_sec))
    fresh = known and age is not None and age <= limit
    return {"ok": fresh, "tf": tf, "age_sec": age,
            "max_age_sec": limit, "known_tf": known,
            "evidence": "TAZE" if fresh else "BAYAT",
            "reason": "" if known else "zaman_dilimi_tanınmadı",
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def fetch_retry(fn, *, attempts: int = 3, base_delay: float = 0.25,
                max_delay: float = MAX_RETRY_DELAY,
                sleep=None) -> dict[str, Any]:
    """Ağ okumasını üstel geri çekilme ile tekrarlar; sonuç her zaman sözleşmeli.

    `sleep` yalnızca testlerde gerçek beklemeyi önlemek için enjekte edilir.
    Başarısızlıkta sessizce None DÖNMEZ: neden kodu ve deneme sayısı döner.
    """
    n = max(1, min(5, int(attempts)))
    delays: list[float] = []
    errors: list[str] = []
    for i in range(n):
        try:
            value = fn()
            return {"ok": True, "attempts": i + 1, "delays": delays,
                    "errors": errors, "value": value,
                    "go": False, "verdict": "NO-GO", "live_allowed": False}
        except Exception as exc:
            errors.append(f"{type(exc).__name__}")
            if i < n - 1:
                d = min(float(max_delay), max(0.0, float(base_delay)) * (2 ** i))
                delays.append(round(d, 3))
                if sleep is not None:
                    sleep(d)
    return {"ok": False, "attempts": n, "delays": delays, "errors": errors,
            "reason": errors[-1] if errors else "bilinmeyen",
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def retry_policy() -> dict[str, Any]:
    return {"ok": True, "max_attempts": 3, "max_delay_sec": MAX_RETRY_DELAY,
            "strategy": "üstel geri çekilme + üst sınır",
            "timeframes": sorted(MAX_AGE_BY_TF),
            "go": False, "verdict": "NO-GO", "live_allowed": False}
