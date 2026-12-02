# -*- coding: utf-8 -*-
"""::DEV — İSTATİSTİKSEL KÂR OLASILIĞI (boş bekleme yerine karar).

Gerçek, KAPANMIŞ 1h mumlardan ölçer:
- DİP DÖNÜŞÜ: RSI<35 ve fiyat SMA20'nin 1 standart sapma altındaysa,
  geçmişte aynı koşuldan sonraki 6 mumun ortalama getirisi ve kazanma oranı.
- MOMENTUM: EMA20/EMA50 yukarı kesişimi + fiyat EMA50 üstü. ::DEV — artık
  momentumın da KENDİ geçmiş olaylarından p-değeri/holdout hesaplanır;
  dip olaylarının p-değeri momentum kararına karışmaz (yanlış red edilirdi).
- BOZULMA: ikisinin de istatistiksel kanıtı yoksa yeni giriş yok; açık
  pozisyon ATR stop / düşüş öngörüsüyle yönetilir.

Look-ahead YOK: olaylar yalnızca i+6 < len(closes) için sayılır; son 6 mum
gelecek getiri hesabına dahil edilmez. Tüm veri gerçek public kline.
"""
from __future__ import annotations

import math
from typing import Any

from ui import akilli_giris as _ag
from ui import bnb_public_data, fee_guard, public_klines

RSI_DIP = 35.0
Z_DIP = -1.0
FORWARD_BARS = 6
MIN_EVENTS = 5


def _rsi_seri(v: list[float], n: int = 14) -> list[float]:
    out = [50.0] * len(v)
    for i in range(n, len(v)):
        g = [max(0.0, v[j] - v[j - 1]) for j in range(i - n + 1, i + 1)]
        l = [max(0.0, v[j - 1] - v[j]) for j in range(i - n + 1, i + 1)]
        ag, al = sum(g) / n, sum(l) / n
        out[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    return out


def _z(v: list[float], i: int, n: int = 20) -> float:
    if i < n:
        return 0.0
    w = v[i - n + 1:i + 1]
    m = sum(w) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in w) / n)
    return (v[i] - m) / sd if sd > 0 else 0.0


def _ema_seri(v: list[float], n: int) -> list[float]:
    """_ag._ema ile aynı formül, ama tüm mumlar için seri döndürür."""
    out = [0.0] * len(v)
    if len(v) < n:
        return out
    k = 2.0 / (n + 1)
    e = sum(v[:n]) / n
    out[n - 1] = e
    for i, x in enumerate(v[n:], start=n):
        e = x * k + e * (1 - k)
        out[i] = e
    return out


def _istatistik(olaylar: list[tuple[int, float]],
                embargo: int = FORWARD_BARS) -> dict[str, Any]:
    """Olay seti için ort/win/t/p ve kronolojik holdout (son %30 dışarıda).

    ::DEV — purge/embargo: eğitimdeki son olayın 6-mumluk ileri getirisi,
    testteki ilk olayın penceresiyle çakışıyordu. Sınırın hemen ardındaki
    `embargo` kadar olay hem eğitime hem teste girmez; böylece locked test
    gerçekten dokunulmamış olur (belge §6).
    """
    n = len(olaylar)
    bol = int(n * 0.7)
    egitim_olaylari = olaylar[:bol]          # keşif / karar istatistiği
    son_idx = egitim_olaylari[-1][0] if egitim_olaylari else -1
    # BAR bazlı purge: eğitimdeki son olayın 6-mumluk getiri penceresiyle
    # çakışan test olayları dışlanır (olay sayısı değil, gerçek mum mesafesi).
    test_olaylari = [x for x in olaylar[bol:] if x[0] > son_idx + embargo]
    train = [r for _, r in egitim_olaylari]
    test = [r for _, r in test_olaylari]
    ort = sum(train) / len(train) if train else 0.0
    win = (sum(1 for x in train if x > 0) / len(train)) if train else 0.0
    test_ort = sum(test) / len(test) if test else 0.0
    if len(train) > 2:
        sd = math.sqrt(sum((x - ort) ** 2 for x in train) / (len(train) - 1))
        se = sd / math.sqrt(len(train)) if sd > 0 else 0.0
        from statistics import NormalDist

        tstat = ort / se if se > 0 else 0.0
        pval = 1.0 - NormalDist().cdf(tstat)
    else:
        tstat, pval = 0.0, 1.0
    return {"n": n, "egitim_n": len(train), "test_n": len(test),
            "ort": ort, "win": win, "test_ort": test_ort,
            "t": tstat, "p": pval}


def analiz(sembol_usdt: str) -> dict[str, Any]:
    try:
        oran = float(bnb_public_data.usdtry() or 0)
    except Exception:
        oran = 0.0
    if oran <= 0:
        return {"izin": False, "neden": "USD/TRY verisi yok", "tur": "yok",
                "p_value": 1.0}
    h1 = _ag.closed(public_klines.fetch(sembol_usdt, "1h", total=320))
    if len(h1) < 100:
        return {"izin": False, "neden": f"kapalı mum yetersiz ({len(h1)})",
                "tur": "yok", "p_value": 1.0}
    c = [float(r[4]) * oran for r in h1]
    rsi = _rsi_seri(c)
    ema20s = _ema_seri(c, 20)
    ema50s = _ema_seri(c, 50)
    ema20, ema50 = ema20s[-1], ema50s[-1]
    zson = _z(c, len(c) - 1)

    # DİP olayları (look-ahead yok).
    dip: list[tuple[int, float]] = []
    for i in range(14, len(c) - FORWARD_BARS):
        if rsi[i] < RSI_DIP and _z(c, i) < Z_DIP:
            dip.append((i, (c[i + FORWARD_BARS] / c[i] - 1.0) * 100.0))

    # MOMENTUM olayları: EMA20 > EMA50 ve fiyat EMA50 üstü olduğu dönemde
    # ÇAKIŞMAYAN 6-mumluk ileri getiri pencereleri. Sadece taze kesişim alsaydık
    # güçlü trendde 1-2 olay çıkardı ve momentum hiç onaylanmazdı. Pencereler
    # üst üste binmediği için bağımsız sayılır; look-ahead yine yok.
    mom: list[tuple[int, float]] = []
    i = 50
    while i < len(c) - FORWARD_BARS:
        if ema20s[i] > ema50s[i] and c[i] > ema50s[i]:
            mom.append((i, (c[i + FORWARD_BARS] / c[i] - 1.0) * 100.0))
            i += FORWARD_BARS
        else:
            i += 1

    dip_s = _istatistik(dip)
    mom_s = _istatistik(mom)

    taker = float(fee_guard.live_fees()["taker_pct"]) * 100.0
    maliyet = 2 * taker + 0.2 + 0.1  # komisyon + kayma + marj

    # ::DEV — KRİTİK: ölçülen edge "RSI<35 VE z<-1 sonrası 6 mum" olduğuna
    # göre, giriş anında DA bu koşul sağlanmalı. Eskiden yalnızca geçmiş
    # istatistik iyi diye her fiyatta "dip_donusu" izni veriliyordu (ölçüldü:
    # RSI 39-43, z -0.6 ile dip alımı yapıldı) — edge hiç uygulanmıyordu.
    dip_sinyal = bool(rsi[-1] < RSI_DIP and zson < Z_DIP)
    dip_guclu = (dip_sinyal and dip_s["n"] >= MIN_EVENTS
                 and dip_s["ort"] > maliyet and dip_s["win"] > 0.5
                 and dip_s["test_ort"] > 0)
    mom_sinyal = bool(ema20 > ema50 and c[-1] > ema50)
    # Trend takibinde kazanma oranı %50'nin altında olabilir (az ama büyük
    # kazançlar); bu yüzden momentumda win şartı aranmaz — ort > maliyet ve
    # holdout > 0 yeterli, FDR p-değeri asıl disiplin.
    mom_guclu = (mom_sinyal and mom_s["n"] >= MIN_EVENTS
                 and mom_s["ort"] > maliyet and mom_s["test_ort"] > 0)

    atr = _ag._atr_pct(h1)
    if dip_guclu:
        tur, aktif = "dip_donusu", dip_s
        neden = (f"istatistiksel dip dönüşü: {dip_s['n']} olay · ort "
                 f"%{dip_s['ort']:+.2f} · kazanma %{dip_s['win']*100:.0f} "
                 f"(maliyet %{maliyet:.2f})")
    elif mom_guclu:
        tur, aktif = "momentum", mom_s
        neden = (f"istatistiksel momentum: {mom_s['n']} kesişim · ort "
                 f"%{mom_s['ort']:+.2f} · holdout %{mom_s['test_ort']:+.2f} "
                 f"(maliyet %{maliyet:.2f})")
    else:
        tur, aktif = "yok", None
        neden = (f"kanıt yok: dip={dip_s['n']} olay ort%{dip_s['ort']:+.2f} "
                 f"win%{dip_s['win']*100:.0f}, şu an dip mi={dip_sinyal} "
                 f"(RSI {rsi[-1]:.1f}, z {zson:.2f}), momentum={mom_sinyal} "
                 f"({mom_s['n']} kesişim ort%{mom_s['ort']:+.2f})")

    # FDR'da kullanılacak p-değeri AKTİF edge'e ait olmalı; aksi halde
    # momentum coin'i dip p-değeriyle yanlış red edilirdi.
    pval = float(aktif["p"]) if aktif else 1.0
    return {"izin": aktif is not None, "tur": tur, "neden": neden,
            "rsi": round(rsi[-1], 2), "z": round(zson, 3),
            "dip_olay": dip_s["n"], "dip_ort_pct": round(dip_s["ort"], 4),
            "dip_win": round(dip_s["win"], 4),
            "mom_olay": mom_s["n"], "mom_ort_pct": round(mom_s["ort"], 4),
            "mom_win": round(mom_s["win"], 4),
            "maliyet_pct": round(maliyet, 3),
            "p_value": round(pval, 6),
            "t_stat": round(float(aktif["t"]) if aktif else 0.0, 3),
            "holdout_ort_pct": round(float(aktif["test_ort"]) if aktif else 0.0, 4),
            "momentum": mom_sinyal, "dip_sinyal": dip_sinyal,
            "atr_pct": round(atr, 4)}
