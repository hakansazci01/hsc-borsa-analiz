"""SİNYAL KALİTE ANALİTİĞİ — kar odaklı ön doğrulama (salt okunur, fail-closed).

Bir stratejiyi backtest'e sokmadan ÖNCE sinyalin gerçekten bilgi taşıyıp
taşımadığını ölçer:

  * rank IC (Spearman) — sinyal ile ileri getiri arasındaki sıra korelasyonu
  * yatay bazlı isabet oranı — 1/5/20 barda yön doğruluğu
  * sinyal bozunumu — IC'nin gecikmeyle nasıl zayıfladığı (yarı ömür)
  * turnover — sinyalin yön değiştirme sıklığı (maliyet üretme eğilimi)
  * breadth — aynı yöndeki sembol oranı

HARD RULES: ağ YOK, emir YOK, config yazma YOK. Küçük örneklemde ``reliable``
False döner ve hiçbir sonuç "edge" olarak yorumlanmaz. Brüt getiri kullanılmaz;
``cost_pct`` verilirse net getiri üzerinden ölçüm yapılır.
"""

from __future__ import annotations

import itertools
import math
from typing import Any

import numpy as np

MIN_SAMPLE = 30


def _array(values: Any) -> np.ndarray:
    try:
        out = np.asarray([float(x) for x in (values or [])], dtype=float)
    except (TypeError, ValueError, OverflowError):
        return np.asarray([], dtype=float)
    return out[np.isfinite(out)]


def _aligned(signal: Any, forwards: Any) -> tuple[np.ndarray, np.ndarray]:
    s, f = _array(signal), _array(forwards)
    n = min(len(s), len(f))
    return s[:n], f[:n]


def _ranks(a: np.ndarray) -> np.ndarray:
    if len(a) == 0:
        return a
    order = np.argsort(a, kind="mergesort")
    ranks = np.empty(len(a), dtype=float)
    i = 0
    while i < len(a):
        j = i
        while j + 1 < len(a) and a[order[j + 1]] == a[order[i]]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def spearman_ic(signal: Any, forward_return: Any, *, cost_pct: float = 0.0) -> dict[str, Any]:
    """Rank IC + yaklaşık p-değeri. Maliyet verilirse net getiri kullanılır."""
    s, f = _aligned(signal, forward_return)
    n = len(s)
    if n < 3:
        return {"ic": None, "n": n, "reliable": False, "reason": "örneklem < 3"}
    cost = max(0.0, float(cost_pct or 0.0))
    net = f - cost
    rs, rf = _ranks(s), _ranks(net)
    if float(np.std(rs)) == 0.0 or float(np.std(rf)) == 0.0:
        return {"ic": 0.0, "n": n, "reliable": False, "reason": "sabit seri"}
    ic = float(np.corrcoef(rs, rf)[0, 1])
    if not math.isfinite(ic):
        ic = 0.0
    # t ≈ IC * sqrt((n-2)/(1-IC^2)); normal yaklaşımı (mütevazı örneklemde temkinli).
    denom = max(1e-12, 1.0 - ic * ic)
    t = ic * math.sqrt(max(0, n - 2) / denom)
    p = float(math.erfc(abs(t) / math.sqrt(2.0)))
    return {
        "ic": round(ic, 6),
        "n": n,
        "t_stat": round(t, 4),
        "p_value": round(p, 6),
        "reliable": bool(n >= MIN_SAMPLE and p < 0.05),
        "cost_pct": cost,
    }


def hit_rate_by_horizon(
    signal: Any, forward_returns: dict[int, Any], *, cost_pct: float = 0.0
) -> dict[str, Any]:
    """1/5/20 gibi yataylarda yön isabeti (sinyal 0 ise nötr sayılmaz)."""
    cost = max(0.0, float(cost_pct or 0.0))
    out: dict[str, Any] = {}
    for horizon, values in (forward_returns or {}).items():
        s, f = _aligned(signal, values)
        if len(s) < 3:
            out[str(horizon)] = {"hit_rate": None, "n": len(s), "reliable": False}
            continue
        direction = np.sign(s)
        ok = (direction * (f - cost)) > 0
        n = len(s)
        rate = float(ok.sum()) / n
        out[str(horizon)] = {
            "hit_rate": round(rate, 6), "n": n,
            "reliable": bool(n >= MIN_SAMPLE),
        }
    return out


def signal_decay(signal: Any, forward_returns: dict[int, Any]) -> dict[str, Any]:
    """IC'nin gecikme (yatay) ile değişimi ve yarı ömür tahmini."""
    curve: dict[str, float | None] = {}
    for horizon in sorted((forward_returns or {}).keys(), key=lambda x: int(x)):
        info = spearman_ic(signal, forward_returns[horizon])
        curve[str(horizon)] = info["ic"]
    valid = [(int(k), abs(v)) for k, v in curve.items() if v is not None]
    half_life = None
    if len(valid) >= 2 and valid[0][1] > 0:
        for (h1, v1), (h2, v2) in itertools.pairwise(valid):
            if v2 <= v1 / 2.0 and h2 > h1:
                half_life = h1 + (h2 - h1) * (v1 - v1 / 2.0) / max(1e-12, v1 - v2)
                break
    return {
        "ic_curve": curve,
        "half_life_hint": round(half_life, 4) if half_life is not None else None,
        "note": "yarı ömür yalnızca gösterge; edge kanıtı değildir",
    }


def turnover(signal: Any) -> dict[str, Any]:
    """Yön değiştirme sıklığı — yüksek turnover maliyet yutar."""
    s = _array(signal)
    if len(s) < 2:
        return {"turnover": None, "reliable": False}
    flips = int(np.sum(np.diff(np.sign(s)) != 0))
    value = flips / (len(s) - 1)
    return {
        "turnover": round(float(value), 6),
        "flips": flips,
        "n": len(s),
        "reliable": bool(len(s) >= MIN_SAMPLE),
        "cost_warning": bool(value > 0.3),
    }


def breadth(signal_matrix: Any) -> dict[str, Any]:
    """Semboller arası yön genişliği (mutlak çoğunluk = 1.0)."""
    if not isinstance(signal_matrix, dict) or not signal_matrix:
        return {"breadth": None, "symbols": 0, "reliable": False}
    latest = []
    for values in signal_matrix.values():
        s = _array(values)
        if len(s):
            latest.append(float(np.sign(s[-1])))
    if not latest:
        return {"breadth": None, "symbols": 0, "reliable": False}
    counts = {1: latest.count(1.0), -1: latest.count(-1.0), 0: latest.count(0.0)}
    dominant = max(counts.get(1, 0), counts.get(-1, 0))
    return {
        "breadth": round(dominant / len(latest), 6),
        "symbols": len(latest),
        "long": counts.get(1, 0),
        "short": counts.get(-1, 0),
        "neutral": counts.get(0, 0),
        "reliable": bool(len(latest) >= 5),
    }


def report(
    signal: Any,
    forward_returns: dict[int, Any],
    *,
    cost_pct: float = 0.0,
    signal_matrix: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Tüm ölçümleri tek, karar vermeyen raporda birleştirir."""
    return {
        "ic": spearman_ic(signal, next(iter((forward_returns or {}).values()), []),
                          cost_pct=cost_pct),
        "hit_rate": hit_rate_by_horizon(signal, forward_returns, cost_pct=cost_pct),
        "decay": signal_decay(signal, forward_returns),
        "turnover": turnover(signal),
        "breadth": breadth(signal_matrix or {}),
        "edge_claim": False,
        "live_allowed": False,
    }
