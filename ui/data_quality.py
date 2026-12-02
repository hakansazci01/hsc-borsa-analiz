"""VERİ KALİTESİ + GECİKME ETKİSİ — boşluk, eksik bar, 15dk gecikme bozulması.

Meta ::ARASTIR8: 10 bağımsız kontrol de veriyi temiz varsayıyor. Gerçek ücretsiz
veri boşluklu ve gecikmeli; bu modül varsayımı doğrular ve sonuçları cezalandırır.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Yalnızca denetim.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def gap_analysis(timestamps: Any, expected_minutes: float = 240.0) -> dict[str, Any]:
    """Beklenen bar aralığına göre eksik bar / boşluk oranı."""
    ts = list(timestamps or [])
    if len(ts) < 5:
        return {"ok": False, "reason": "bosluk:veri_yok", "live_allowed": False}
    secs = []
    for i in range(1, len(ts)):
        try:
            secs.append((ts[i] - ts[i - 1]).total_seconds())
        except (TypeError, AttributeError):
            try:
                secs.append(float(ts[i]) - float(ts[i - 1]))
            except (TypeError, ValueError):
                return {"ok": False, "reason": "bosluk:zaman_yok", "live_allowed": False}
    exp = max(1.0, float(expected_minutes) * 60.0)
    deltas = [int(round(s / exp)) - 1 for s in secs]
    missing = sum(max(0, d) for d in deltas)
    gaps = sum(1 for d in deltas if d > 0)
    total = len(secs) + missing
    ratio = missing / total if total else 0.0
    return {"ok": True, "bars": len(ts), "missing_bars": missing,
            "gap_count": gaps, "max_gap_bars": max(deltas, default=0),
            "gap_ratio": round(ratio, 6),
            "clean": ratio <= 0.01, "live_allowed": False}


def staleness(last_bar_ts: Any, now_ts: Any = None,
              expected_delay_min: float = 15.0, tolerance_min: float = 10.0) -> dict[str, Any]:
    """Son barın yaşı beklenen gecikmeyi aşıyor mu?"""
    try:
        last = float(last_bar_ts.timestamp()) if hasattr(last_bar_ts, "timestamp") else float(last_bar_ts)
    except (TypeError, ValueError, AttributeError):
        return {"ok": False, "reason": "gecikme:veri_yok", "live_allowed": False}
    import time as _t
    now = float(now_ts) if now_ts is not None else _t.time()
    age_min = max(0.0, (now - last) / 60.0)
    expected = max(0.0, float(expected_delay_min))
    excess = max(0.0, age_min - expected)
    return {"ok": True, "age_min": round(age_min, 3), "expected_min": expected,
            "excess_min": round(excess, 3),
            "fresh": excess <= float(tolerance_min), "live_allowed": False}


def delay_distortion(returns: Any, delay_bars: int = 1) -> dict[str, Any]:
    """Gecikmeli sinyalin ileri getiriyle ilişkisinin bozulması.

    Sinyal = önceki bar getirisinin işareti. Temiz sinyal t anında bilinir;
    gecikmeli sinyal t-delay anında bilinir → aynı getiriye uygulanınca
    korelasyon düşer/yanıt kayar.
    """
    r = np.asarray([_fin(x) for x in ([] if returns is None else returns)], dtype=float)
    d = int(delay_bars)
    if len(r) < 40 or d < 0 or d > 10:
        return {"ok": False, "reason": "gecikme_bozulma:veri_yok", "live_allowed": False}
    sig = np.sign(r)
    y = r
    def _ic(x: np.ndarray, yy: np.ndarray) -> float:
        if np.std(x) == 0 or np.std(yy) == 0:
            return 0.0
        v = float(np.corrcoef(x, yy)[0, 1])
        return v if math.isfinite(v) else 0.0
    # temiz: s[t] → t+1 getirisi. gecikmeli: s[t] → t+1+d getirisi
    n_clean = len(r) - 1
    clean = _ic(sig[:n_clean], y[1:1 + n_clean])
    if d == 0:
        delayed = clean
    else:
        n_delayed = len(r) - 1 - d
        delayed = _ic(sig[:n_delayed], y[1 + d:1 + d + n_delayed])
    loss = abs(clean) - abs(delayed)
    return {"ok": True, "clean_ic": round(clean, 6),
            "delayed_ic": round(delayed, 6),
            "ic_loss": round(loss, 6),
            "delay_bars": d,
            "note": "gecikme sinyal-getiri hizasını kaydırır",
            "live_allowed": False}


def quality_factor(gap_ratio: float, excess_min: float, *,
                   max_gap_ratio: float = 0.05, max_excess_min: float = 30.0) -> dict[str, Any]:
    """Veri kalitesi katsayısı (0..1) — kötü veride iddia cezalandırılır."""
    g, e = _fin(gap_ratio), _fin(excess_min)
    if g is None or e is None:
        return {"ok": False, "reason": "kalite:veri_yok", "live_allowed": False}
    gp = max(0.0, 1.0 - g / max(1e-9, max_gap_ratio))
    ep = max(0.0, 1.0 - e / max(1e-9, max_excess_min))
    factor = min(gp, ep)
    return {"ok": True, "factor": round(factor, 6), "gap_penalty": round(gp, 6),
            "delay_penalty": round(ep, 6), "live_allowed": False}


def audit(gaps: Any, stale: Any, distortion: Any) -> dict[str, Any]:
    """Birleşik denetim — kalite şüpheliyse sonuç geçersiz, NO-GO."""
    if not (gaps.get("ok") and stale.get("ok") and distortion.get("ok")):
        return {"ok": False, "reason": "kalite_audit:veri_yok", "live_allowed": False}
    qf = quality_factor(gaps["gap_ratio"], stale["excess_min"])
    usable = bool(gaps["clean"] and stale["fresh"]) and qf["factor"] > 0.5
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "gap_ratio": gaps["gap_ratio"], "missing_bars": gaps["missing_bars"],
            "staleness_excess_min": stale["excess_min"],
            "ic_loss": distortion["ic_loss"], "quality_factor": qf["factor"],
            "data_usable": usable,
            "reason": ("veri kalitesi/gecikme denetimi altyapıdır; "
                       "bozuk veride edge iddiası geçersiz, karar etkilemez"),
            "live_allowed": False}
