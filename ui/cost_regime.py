"""MALİYET REJİMİ — spread + kayma + komisyonun vol/hacim rejimine göre değişimi.

Meta ::ARASTIR6: şu an sabit %0,60 (60 bp round-trip) kullanılıyor. Gerçek
spread volatilitede açılır, düşük hacimde genişler; kayma katılımla artar.
Bu modül MEVCUT MALİYETİ YERİNE GEÇMEZ — yalnızca rejim duyarlılığını ölçer
ve NO-GO'yu güçlendirir. Canlı emir YOK, brüt kâr iddiası YOK.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ui import fee_model

BASE_VOL_K = 0.60      # volatilite z-score başına spread artışı
BASE_ILLIQ_K = 0.40    # hacim z-score negatifi başına spread artışı
SLIP_VOL_K = 0.80      # volatilite z-score başına kayma artışı
SLIP_PART_K = 1.50     # katılım oranı başına kayma artışı


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _zlastic(x: np.ndarray, window: int = 40) -> np.ndarray:
    """Causal rolling z-score: yalnızca geçmiş pencere kullanır."""
    out = np.zeros(len(x), dtype=float)
    w = max(10, int(window))
    for t in range(len(x)):
        hist = x[max(0, t - w):t]
        if len(hist) < 10:
            continue
        sd = float(np.std(hist))
        out[t] = (float(x[t]) - float(np.mean(hist))) / sd if sd > 0 else 0.0
    return out


def regime_series(log_returns: Any, volumes: Any, *, window: int = 40) -> dict[str, Any]:
    """Volatilite ve hacim z-score'lerinden rejim serisi (causal)."""
    r = np.asarray([_fin(x) for x in ([] if log_returns is None else log_returns)], dtype=float)
    v = np.asarray([_fin(x) for x in ([] if volumes is None else volumes)], dtype=float)
    n = min(len(r), len(v))
    if n < window + 10:
        return {"ok": False, "reason": "rejim:veri_yok", "live_allowed": False}
    vol = _zlastic(np.abs(r[:n]), window)
    lv = _zlastic(np.log(np.maximum(v[:n], 1e-9)), window)
    names = []
    for i in range(n):
        vz, qz = float(vol[i]), float(lv[i])
        hot = vz > 1.0
        thin = qz < -1.0
        names.append("volatil+dar" if hot and thin else "volatil" if hot else
                     "dar" if thin else "sakin")
    return {"ok": True, "vol_z": vol.tolist(), "volume_z": lv.tolist(),
            "regimes": names, "n": n,
            "note": "rolling z-score yalnızca geçmişi kullanır",
            "live_allowed": False}


def regime_cost(vol_z: float, volume_z: float, participation: float = 0.0,
                settings: Any = None) -> dict[str, Any]:
    """Rejim + katılıma göre round-trip maliyet (bp).

    commission sabit (config), spread vol/hacim ile genişler, kayma vol ve
    katılımla artar. Tüm katsayılar temkinli üst sınır davranışlıdır.
    """
    vz = max(0.0, float(vol_z))
    illiq = max(0.0, -float(volume_z))
    part = min(1.0, max(0.0, float(participation)))
    m = fee_model.from_config(settings)
    comm_bps = float(m["commission_pct"]) * 10000.0
    base_spread = float(m["spread_pct"]) * 10000.0
    base_slip = float(m["slippage_pct"]) * 10000.0
    spread = base_spread * (1.0 + BASE_VOL_K * vz) * (1.0 + BASE_ILLIQ_K * illiq)
    slip = base_slip * (1.0 + SLIP_VOL_K * vz + SLIP_PART_K * part)
    round_trip = 2.0 * comm_bps + spread + 2.0 * slip
    return {"ok": True, "commission_bps": round(comm_bps, 4),
            "spread_bps": round(spread, 4), "slippage_bps": round(slip, 4),
            "round_trip_bps": round(round_trip, 4),
            "fixed_round_trip_bps": round(float(m["round_trip_taker_pct"]) * 10000.0, 4),
            "live_allowed": False}


def net_after_cost(gross_bps: float, cost_bps: float) -> dict[str, Any]:
    """Yalnızca maliyet-sonrası NET sonuç sayılır."""
    g, c = _fin(gross_bps), _fin(cost_bps)
    if g is None or c is None:
        return {"ok": False, "reason": "net:veri_yok", "live_allowed": False}
    net = g - c
    return {"ok": True, "gross_bps": g, "cost_bps": c, "net_bps": round(net, 4),
            "profitable": net > 0, "verdict": "GO-adayı" if net > 0 else "NO-GO",
            "note": "brüt kâr iddiası yok; net > 0 bile tek başına GO değil",
            "live_allowed": False}


def audit(regime: Any, participation: float = 0.0, settings: Any = None) -> dict[str, Any]:
    """Rejim maliyetlerinin sabit modele göre dağılımı — NO-GO korunur."""
    if not regime.get("ok"):
        return {"ok": False, "reason": "maliyet_audit:veri_yok", "live_allowed": False}
    zs = regime["vol_z"]
    qs = regime["volume_z"]
    costs = [regime_cost(float(a), float(b), participation, settings)["round_trip_bps"]
             for a, b in zip(zs, qs)]
    fixed = costs[0] if not costs else regime_cost(0.0, 0.0, 0.0, settings)["fixed_round_trip_bps"]
    worst = max(costs) if costs else 0.0
    over = sum(1 for c in costs if c > fixed)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "fixed_bps": round(float(fixed), 4), "worst_regime_bps": round(worst, 4),
            "worst_multiple": round(worst / fixed, 3) if fixed else None,
            "bars_over_fixed": over, "total_bars": len(costs),
            "reason": ("maliyet rejimi sabit modeli yetersiz kılar; "
                       "NET maliyet-sonrası sonuçlar zaten NO-GO"),
            "live_allowed": False}
