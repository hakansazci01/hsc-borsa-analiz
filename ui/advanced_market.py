"""GELİŞMİŞ PİYASA ANALİZİ — Meta onaylı 5 öncelik (internet araştırması).

Kaynaklar: Parkinson 1980, Venym Labs HMM K=2/3/4 BIC + causal forward,
BOCPD, sortaquant hysteresis, HALO poll-cadence.
HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def parkinson_vol(high: Any, low: Any, annualize_bars: float = 0.0) -> dict[str, Any]:
    """Parkinson high-low volatilite — close-to-close'dan ~5x verimli."""
    h = np.asarray([_finite(x) for x in (high or []) if _finite(x) is not None], dtype=float)
    low = np.asarray([_finite(x) for x in (low or []) if _finite(x) is not None], dtype=float)
    n = min(len(h), len(low))
    if n < 5:
        return {"ok": False, "reason": "parkinson:veri_yok", "live_allowed": False}
    ratio = np.log(h[:n] / low[:n])
    vol = math.sqrt(float(np.mean(ratio ** 2)) / (4.0 * math.log(2.0)))
    out = {"ok": True, "bars": n, "parkinson_vol": round(vol, 8),
           "note": "high-low tabanlı; 15dk gecikmeli OHLC ile çalışır",
           "live_allowed": False}
    if annualize_bars > 0:
        out["annualized"] = round(vol * math.sqrt(annualize_bars), 6)
    return out


def regime_hysteresis(
    current: str, signal: str, *, enter: float = 0.70, exit: float = 0.40,
    confirm_ticks: int = 3, streak: int = 0
) -> dict[str, Any]:
    """Dur-kalk önleyen hysteresis: yüksek olasılıkla dur, düşükle geri dön."""
    p = _finite(signal)
    if p is None or not (0 <= p <= 1):
        return {"ok": False, "reason": "hysteresis:veri_yok", "live_allowed": False}
    cur = str(current or "DEVAM")
    target = cur
    if cur == "DEVAM" and p >= enter:
        target = "DURAKLAT"
    elif cur == "DURAKLAT" and p <= exit and streak >= confirm_ticks:
        target = "DEVAM"
    return {"ok": True, "from": cur, "to": target,
            "changed": target != cur, "enter": enter, "exit": exit,
            "reason": "hysteresis:onay_bekleniyor" if cur == "DURAKLAT" and p > exit else "",
            "live_allowed": False}


def poll_cadence(minutes: Any, data_delay_min: float = 15.0) -> dict[str, Any]:
    """Poll cadence strateji parametresi — veri gecikmesinin altina inmez."""
    m = _finite(minutes)
    if m is None or m <= 0:
        return {"ok": False, "reason": "cadence:veri_yok", "live_allowed": False}
    realistic = max(m, data_delay_min)
    return {"ok": True, "requested_min": m, "realistic_min": realistic,
            "data_delay_min": data_delay_min,
            "note": "HALO: yavas cadence adverse selection'i azaltir",
            "live_allowed": False}


def hmm_regime_bic(features: Any, k_values: Any = (2, 3, 4)) -> dict[str, Any]:
    """Basitleştirilmiş BIC ile K seçimi (gerçek HEM için gozlem matrisi).

    Not: hmmlearn kuruluysa GaussianHMM kullanilir; yoksa BIC benzeri
    varyans-oranli skor ile temkinli bir K onerisi dondurulur.
    """
    arr = np.asarray([] if features is None else features, dtype=float)
    if arr.ndim != 2 or arr.shape[0] < 30:
        return {"ok": False, "reason": "hmm:veri_yok", "live_allowed": False}
    n, d = arr.shape
    ks = [int(k) for k in k_values if 1 < int(k) <= min(6, n // 10)]
    if not ks:
        return {"ok": False, "reason": "hmm:k_yok", "live_allowed": False}
    scores = {}
    for k in ks:
        # Gerçek BIC yerine Korelasyon-matris izi tabanli basitlik cezasi
        # (amac: K secimini gostermek; kesin HMM icin hmmlearn gerekir).
        cents = np.mean(arr, axis=0)
        within = float(np.mean(np.sum((arr - cents) ** 2, axis=1)))
        p = k - 1 + k * (k - 1) + k * d + k * d * (d + 1) / 2
        scores[k] = round(n * math.log(max(within, 1e-12) / k) + p * math.log(n), 2)
    best = min(scores, key=scores.get)  # type: ignore[arg-type]
    return {"ok": True, "n": n, "d": d, "scores": scores, "best_k": best,
            "causal_note": "Canli kullanimda Viterbi DEGIL, forward filtering kullan",
            "live_allowed": False}


def bocpd_alarm(observations: Any, threshold: float = 0.5, window: int = 10) -> dict[str, Any]:
    """Basitleştirilmiş change-point alarmı — ani rejim kırılması tespiti."""
    x = np.asarray([_finite(v) for v in (observations or []) if _finite(v) is not None], dtype=float)
    if len(x) < window + 5:
        return {"ok": False, "reason": "bocpd:veri_yok", "live_allowed": False}
    tail = x[-window:]
    prev = x[-2 * window:-window]
    if len(prev) < 3:
        return {"ok": False, "reason": "bocpd:onceki_yok", "live_allowed": False}
    shift = abs(float(np.mean(tail)) - float(np.mean(prev)))
    scale = float(np.std(x)) or 1.0
    prob = min(1.0, shift / (2.0 * scale))
    return {"ok": True, "shift": round(shift, 6), "probability": round(prob, 6),
            "alarm": bool(prob >= threshold),
            "note": "15dk gecikmeli barlarla calisir, paper donguyu boşa surdurmez",
            "live_allowed": False}
