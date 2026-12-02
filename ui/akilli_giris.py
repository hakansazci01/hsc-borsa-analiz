# -*- coding: utf-8 -*-
"""::DEV — MD şartnamesi: rejim filtreli akıllı giriş + risk bazlı boyut.

Kaynak: binance_tr_algoritmik_sistem.md §3 ve §4.
- Sinyal 1h, rejim 4h — YALNIZCA KAPANMŞ mumlar (look-ahead yok).
- EMA20>EMA50, close4h>EMA200(4h), ADX>=18, RSI 50-68, hacim>=SMA20.
- Beklenen hareket (ATR%) > 2*fee + 2*slippage + güvenlik marjı.
- Boyut: risk_per_trade %0,5 ve stop mesafesine göre; azami %25 sermaye.
Yalnızca okur/hesaplar, emir GÖNDERMEZ; fail-closed (veri yoksa izin yok).
"""
from __future__ import annotations

import time
from typing import Any

from ui import bnb_public_data, fee_guard, public_klines

MIN_ADX = 18.0
RSI_LOW, RSI_HIGH = 50.0, 68.0
RISK_PER_TRADE = 0.005
MAX_POSITION_FRACTION = 0.25
ATR_MULT = 1.5
MIN_STOP_PCT = 0.005
SLIPPAGE_PCT = 0.001
SAFETY_MARGIN_PCT = 0.001


def closed(rows: list[list[Any]]) -> list[list[Any]]:
    """Açık (henüz kapanmamış) mumu at — sinyal yalnızca kapalı mumda."""
    now = int(time.time() * 1000)
    return [r for r in rows if int(r[6]) <= now]


def _ema(v: list[float], n: int) -> float:
    if len(v) < n:
        return 0.0
    k = 2.0 / (n + 1)
    e = sum(v[:n]) / n
    for x in v[n:]:
        e = x * k + e * (1 - k)
    return e


def _rsi(v: list[float], n: int = 14) -> float:
    if len(v) < n + 1:
        return 0.0
    gains = [max(0.0, v[i] - v[i - 1]) for i in range(-n, 0)]
    losses = [max(0.0, v[i - 1] - v[i]) for i in range(-n, 0)]
    ag, al = sum(gains) / n, sum(losses) / n
    if al == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + ag / al)


def _adx(rows: list[list[Any]], n: int = 14) -> float:
    if len(rows) < n * 2:
        return 0.0
    trs, plus, minus = [], [], []
    for i in range(1, len(rows)):
        h, l, pc = float(rows[i][2]), float(rows[i][3]), float(rows[i - 1][4])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
        up, dn = h - float(rows[i - 1][2]), float(rows[i - 1][3]) - l
        plus.append(up if up > dn and up > 0 else 0.0)
        minus.append(dn if dn > up and dn > 0 else 0.0)
    if not trs:
        return 0.0
    atr = sum(trs[-n:]) / n
    if atr <= 0:
        return 0.0
    return 100.0 * abs(sum(plus[-n:]) - sum(minus[-n:])) / n / atr


def _atr_pct(rows: list[list[Any]], n: int = 14) -> float:
    if len(rows) < n + 1:
        return 0.0
    trs = []
    for i in range(-n, 0):
        h, l, pc = float(rows[i][2]), float(rows[i][3]), float(rows[i - 1][4])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    px = float(rows[-1][4])
    return (sum(trs) / n / px * 100.0) if px > 0 else 0.0


def kontrol(sembol_usdt: str) -> tuple[bool, str, dict[str, Any]]:
    """Akıllı giriş koşulları. sembol örn. BTCUSDT."""
    try:
        oran = float(bnb_public_data.usdtry() or 0)
    except Exception:
        oran = 0.0
    if oran <= 0:
        return False, "USD/TRY verisi yok", {}
    h1 = closed(public_klines.fetch(sembol_usdt, "1h", total=220))
    h4 = closed(public_klines.fetch(sembol_usdt, "4h", total=220))
    if len(h1) < 60 or len(h4) < 205:
        return False, f"yetersiz kapalı mum (1h={len(h1)}, 4h={len(h4)})", {}
    c1 = [float(r[4]) * oran for r in h1]
    v1 = [float(r[5]) for r in h1]
    c4 = [float(r[4]) * oran for r in h4]
    ema20, ema50, ema200 = _ema(c1, 20), _ema(c1, 50), _ema(c4, 200)
    adx, rsi = _adx(h1), _rsi(c1)
    vol_ok = v1[-1] >= (sum(v1[-20:]) / 20.0)
    atrp = _atr_pct(h1)
    taker = float(fee_guard.live_fees()["taker_pct"]) * 100.0
    esik = 2 * taker + 2 * SLIPPAGE_PCT * 100 + SAFETY_MARGIN_PCT * 100
    # MD §3.4(5): spread/L2 derinliği — temiz değilse giriş yok (fail-closed).
    l2_ok = True
    l2_neden = ""
    try:
        from ui import order_flow as _of

        _l2 = _of.check(sembol_usdt[:-4] + "_TRY" if sembol_usdt.endswith("USDT")
                        else sembol_usdt)
        l2_ok, l2_neden = bool(_l2.get("ok")), str(_l2.get("reason") or "")
    except Exception as exc:
        l2_ok, l2_neden = False, f"L2 okunamadı ({type(exc).__name__})"

    sebepler = []
    if not l2_ok:
        sebepler.append(f"L2/spread: {l2_neden}")
    if not (ema20 > ema50):
        sebepler.append("EMA20<EMA50")
    if not (c4[-1] > ema200):
        sebepler.append("4h EMA200 altı")
    if adx < MIN_ADX:
        sebepler.append(f"ADX {adx:.1f}<{MIN_ADX}")
    if not (RSI_LOW <= rsi <= RSI_HIGH):
        sebepler.append(f"RSI {rsi:.1f} aralık dışı")
    if not vol_ok:
        sebepler.append("hacim < SMA20")
    if atrp <= esik:
        sebepler.append(f"ATR %{atrp:.2f} ≤ maliyet eşiği %{esik:.2f}")
    detay = {"ema20": ema20, "ema50": ema50, "ema200_4h": ema200,
             "adx": round(adx, 2), "rsi": round(rsi, 2),
             "vol_ok": vol_ok, "atr_pct": round(atrp, 3),
             "maliyet_esigi_pct": round(esik, 3), "kapali_mum": len(h1),
             "l2_ok": l2_ok, "l2_neden": l2_neden}
    return (not sebepler), ("; ".join(sebepler) if sebepler else "rejim+ giriş onaylı"), detay


def hizli_kontrol(sembol_usdt: str) -> tuple[bool, str, dict[str, Any]]:
    """KÂR ODAKLI HIZLI GİRİŞ (tam rejim yerine döngü mantığı).

    Kullanıcı stratejisi: olasılıklı coini al, yükselirken tut, düşüşte sat
    ve parçalı sermayeyi başka kâr odaklı alana kaydır. Bunun için katı
    'boğa rejimi' şartı gerekmez; yeterli kanıt şunlardır:
      - taze KAPALI mum var,
      - fiyat EMA50 üstünde (hafif trend),
      - beklenen hareket (ATR%) al+sat komisyonunu karşılıyor,
      - L2/spread temiz.
    Tam EMA200/ADX/RSI filtresi `kontrol()` içinde yüksek ikna modu olarak
    kalır; boş beklemeyi önlemek için girişte hızlı kapı kullanılır.
    """
    try:
        oran = float(bnb_public_data.usdtry() or 0)
    except Exception:
        oran = 0.0
    if oran <= 0:
        return False, "USD/TRY verisi yok", {}
    h1 = closed(public_klines.fetch(sembol_usdt, "1h", total=120))
    if len(h1) < 60:
        return False, f"kapalı mum yetersiz ({len(h1)})", {}
    c1 = [float(r[4]) * oran for r in h1]
    ema50 = _ema(c1, 50)
    atrp = _atr_pct(h1)
    taker = float(fee_guard.live_fees()["taker_pct"]) * 100.0
    esik = 2 * taker + 2 * SLIPPAGE_PCT * 100 + SAFETY_MARGIN_PCT * 100
    l2_ok, l2_neden = True, ""
    try:
        from ui import order_flow as _of

        try_symbol = (sembol_usdt[:-4] + "_TRY"
                      if sembol_usdt.endswith("USDT") else sembol_usdt)
        _l2 = _of.check(try_symbol)
        l2_ok, l2_neden = bool(_l2.get("ok")), str(_l2.get("reason") or "")
    except Exception as exc:
        l2_ok, l2_neden = False, f"L2 okunamadı ({type(exc).__name__})"
    sebepler = []
    if ema50 <= 0 or c1[-1] <= ema50:
        sebepler.append("fiyat EMA50 altında")
    if atrp <= esik:
        sebepler.append(f"ATR %{atrp:.2f} ≤ maliyet eşiği %{esik:.2f}")
    if not l2_ok:
        sebepler.append(f"L2/spread: {l2_neden}")
    detay = {"ema50": round(ema50, 4), "atr_pct": round(atrp, 3),
             "maliyet_esigi_pct": round(esik, 3),
             "kapali_mum": len(h1), "l2_ok": l2_ok}
    return (not sebepler), ("; ".join(sebepler) if sebepler
                            else "hızlı giriş onaylı: trend + maliyet + L2"), detay


def pozisyon_try(equity: float, entry: float, atr_pct: float) -> tuple[float, float]:
    """Risksal boyut: %0,5 risk, stop=1.5*ATR, azami %25 sermaye.

    ::DEV — Volatilite hedefi: hedef günlük getiri %2 (ATR bazlı).
    ATR > hedefse pozisyon küçültülür, düşükse büyütülür — böylece
    her pozisyon yaklaşık aynı $ risk taşır (volatilite hedefi).
    Tavan: %0,5 risk ve %25 sermaye.
    """
    equity = max(0.0, float(equity))
    stop_pct = max(MIN_STOP_PCT, ATR_MULT * float(atr_pct) / 100.0)
    risk = equity * RISK_PER_TRADE
    # Volatilite hedefi: günlük hedef getiri %2. ATR bu hedefin üzerine
    # çıkarsa riskal boyut orantılı küçülür (target-vol scaling).
    TARGET_VOL_PCT = 2.0
    atr_d = float(atr_pct) / 100.0
    if atr_d > 0:
        scale = min(1.0, TARGET_VOL_PCT / 100.0 / atr_d)
        risk *= scale
    qty_by_risk = risk / (entry * stop_pct) if entry > 0 and stop_pct > 0 else 0.0
    cap = equity * MAX_POSITION_FRACTION / entry if entry > 0 else 0.0
    return round(min(qty_by_risk, cap) * entry, 2), round(stop_pct, 5)
