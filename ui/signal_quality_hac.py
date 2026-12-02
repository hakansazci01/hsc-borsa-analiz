"""HAC / NEWEY-WEST SİNYAL KALİTESİ — internet araştırmasıyla güçlendirme.

Kaynaklar: ML4T Diagnostic (HAC-adjusted IC), QuantJourney, FreshQuants,
Grinold 1989, Hansen-Hodrick 1980.

Sorun: örtüşen forward return'ler IC serisini otokorele yapar; naive t-stat
anlamlılığı şişirir. Çözüm: Newey-West (Bartlett) HAC standart hata, ICIR,
blok bootstrap CI, Holm çoklu-test düzeltmesi, rolling IC kararlılığı.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

MIN_SAMPLE = 20


def _array(v: Any) -> np.ndarray:
    if v is None:
        return np.asarray([], dtype=float)
    try:
        if isinstance(v, np.ndarray):
            a = v.astype(float)
        else:
            a = np.asarray([float(x) for x in v], dtype=float)
    except (TypeError, ValueError, OverflowError):
        return np.asarray([], dtype=float)
    return a[np.isfinite(a)]


def newey_west_stats(ic_series: Any, label_horizon: int = 5) -> dict[str, Any]:
    """Ortalama IC için Newey-West HAC t/p (Bartlett çekirdeği, lag=h-1)."""
    x = _array(ic_series)
    n = len(x)
    if n < MIN_SAMPLE:
        return {"ok": False, "reason": "hac:örneklem_yok", "live_allowed": False}
    h = max(1, int(label_horizon))
    lags = min(n // 2, max(1, h - 1))
    mean = float(np.mean(x))
    dev = x - mean
    gamma0 = float(np.mean(dev * dev))
    var = gamma0
    for lag in range(1, lags + 1):
        cov = float(np.mean(dev[lag:] * dev[:-lag]))
        weight = 1.0 - lag / (lags + 1.0)  # Bartlett
        var += 2.0 * weight * cov
    var = max(var, 1e-15)
    hac_se = math.sqrt(var / n)
    naive_se = math.sqrt(gamma0 / n)
    t_hac = mean / hac_se if hac_se > 0 else 0.0
    t_naive = mean / naive_se if naive_se > 0 else 0.0
    p = float(math.erfc(abs(t_hac) / math.sqrt(2.0)))
    return {
        "ok": True, "n": n, "mean_ic": round(mean, 6),
        "hac_se": round(hac_se, 6), "naive_se": round(naive_se, 6),
        "t_hac": round(t_hac, 4), "t_naive": round(t_naive, 4),
        "inflation": round(t_naive / t_hac, 4) if abs(t_hac) > 1e-12 else None,
        "p_value": round(p, 6), "lags": lags, "horizon": h,
        "significant": bool(p < 0.05 and mean > 0),
        "live_allowed": False,
    }


def icir(ic_series: Any, annualize: bool = False) -> dict[str, Any]:
    """ICIR = mean(IC)/std(IC); yıllıklandırma √12 (varsayımla birlikte)."""
    x = _array(ic_series)
    if len(x) < MIN_SAMPLE:
        return {"ok": False, "reason": "icir:örneklem_yok", "live_allowed": False}
    sd = float(np.std(x, ddof=1))
    if sd <= 0:
        return {"ok": False, "reason": "icir:sabit_seri", "live_allowed": False}
    value = float(np.mean(x)) / sd
    out = {"ok": True, "icir": round(value, 6), "annualized": False,
           "note": "√12 yıllıklandırma otokorelasyonda açıklayıcıdır, kanıt değil",
           "live_allowed": False}
    if annualize:
        out["icir_annualized"] = round(value * math.sqrt(12), 6)
        out["annualized"] = True
    return out


def block_bootstrap_ci(ic_series: Any, horizon: int = 5, rounds: int = 2000) -> dict[str, Any]:
    """Blok bootstrap %95 CI — blok uzunluğu = horizon (otokorelasyonu korur)."""
    x = _array(ic_series)
    n = len(x)
    if n < MIN_SAMPLE or horizon < 1:
        return {"ok": False, "reason": "bootstrap:veri_yok", "live_allowed": False}
    rng = np.random.default_rng(42)
    block = max(1, int(horizon))
    means = []
    for _ in range(int(rounds)):
        parts = []
        while sum(len(p) for p in parts) < n:
            start = int(rng.integers(0, max(1, n - block + 1)))
            parts.append(x[start:start + block])
        sample = np.concatenate(parts)[:n]
        means.append(float(np.mean(sample)))
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"ok": True, "low": round(float(lo), 6), "high": round(float(hi), 6),
            "excludes_zero": bool(lo > 0 or hi < 0), "rounds": rounds,
            "live_allowed": False}


def holm_correction(p_values: Any) -> dict[str, Any]:
    """Holm adım-aşağı çoklu test düzeltmesi (aile-wise FWER kontrolü)."""
    if not isinstance(p_values, (dict, list, tuple)):
        return {"ok": False, "reason": "holm:veri_yok", "live_allowed": False}
    pairs = list(p_values.items()) if isinstance(p_values, dict) else [(str(i), p) for i, p in enumerate(p_values)]
    vals = [(name, float(p)) for name, p in pairs if p is not None]
    vals.sort(key=lambda x: x[1])
    m = len(vals)
    out = {}
    for i, (name, p) in enumerate(vals):
        adj = min(1.0, (m - i) * p)
        out[str(name)] = round(adj, 6)
    return {"ok": True, "adjusted": out, "family_size": m,
            "any_significant": any(v < 0.05 for v in out.values()),
            "live_allowed": False}


def rolling_ic_stability(ic_series: Any, window: int = 20) -> dict[str, Any]:
    """Rolling IC eğrisi; işaret istikrarı ve rejim tuzağı kontrolü."""
    x = _array(ic_series)
    if len(x) < window + 5:
        return {"ok": False, "reason": "rolling:veri_yok", "live_allowed": False}
    means = np.convolve(x, np.ones(window) / window, mode="valid")
    positive = float(np.mean(means > 0))
    return {"ok": True, "windows": len(means), "positive_share": round(positive, 6),
            "stable": bool(positive >= 0.7 or positive <= 0.3),
            "note": "tek rejimde yoğunlaşan IC, rejim yatırımıdır",
            "live_allowed": False}
