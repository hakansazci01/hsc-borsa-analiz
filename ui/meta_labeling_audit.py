"""META-LABELING DENETİMİ — López de Prado (2018) + 2026 42-enstrüman çalışması.

BULGU: İkincil (meta) model yönü DEĞİŞTİRMEZ; sadece "bu bahsi alayım mı?"
sorusunu yanıtlar. 42 enstrümanda PF/SR yükselir AMA 0/42 DSR>0.95 geçer.
Yani meta-labeling bir **precision filtresidir, alpha kaynağı değildir**.
Edge'siz birincil sinyali kurtaramaz — tam bizim NO-GO'yu destekler.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
Bu modül yalnızca denetim raporu üretir; HİÇBİR kararı etkilemez.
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


def triple_barrier(close: Any, high: Any, low: Any, side: Any, *,
                   pt_mult: float = 2.0, sl_mult: float = 1.0,
                   max_bars: int = 10, min_bars: int = 20) -> dict[str, Any]:
    """Üç bariyer etiketlemesi (ilk dokunuş), causal sigma ile.

    side: +1 uzun, -1 kısa. Kar bariyeri 2σ, zarar 1σ, dikey max_bars.
    Sigma her olay için yalnızca GEÇMİŞ getirilerden (expanding) hesaplanır.
    """
    _c = [] if close is None else close
    _h = [] if high is None else high
    _l = [] if low is None else low
    _s = [] if side is None else side
    c = np.asarray([_fin(x) for x in _c], dtype=float)
    h = np.asarray([_fin(x) for x in _h], dtype=float)
    low = np.asarray([_fin(x) for x in _l], dtype=float)
    s = np.asarray([_fin(x) for x in _s], dtype=float)
    n = min(len(c), len(h), len(low), len(s))
    if n < min_bars + max_bars + 2:
        return {"ok": False, "reason": "tb:veri_yok", "live_allowed": False}
    rets = np.diff(np.log(c[:n]))
    events: list[dict[str, Any]] = []
    for i in range(min_bars, n - 1):
        sd = float(np.std(rets[:i]))
        if not sd or not math.isfinite(sd):
            continue
        sd = max(sd, 1e-9)
        direction = 1.0 if s[i] > 0 else -1.0
        end = min(n - 1, i + max_bars)
        label = 0
        t1 = end
        for j in range(i + 1, end + 1):
            fav = (h[j] if direction > 0 else low[j]) / c[i] - 1.0
            adv = (low[j] if direction > 0 else h[j]) / c[i] - 1.0
            if direction * fav >= pt_mult * sd:
                label, t1 = 1, j
                break
            if direction * adv <= -sl_mult * sd:
                label, t1 = -1, j
                break
        if label == 0:
            term = direction * (c[end] / c[i] - 1.0)
            label = 1 if term > sd * 0.5 else (-1 if term < -sd * 0.5 else 0)
        events.append({"i": i, "t1": t1, "label": label})
    return {"ok": True, "events": events, "n_events": len(events),
            "pt_mult": pt_mult, "sl_mult": sl_mult, "max_bars": max_bars,
            "note": "sigma expanding (causal); ilk dokunuş", "live_allowed": False}


def sample_uniqueness(events: Any, n_bars: int) -> dict[str, Any]:
    """Eşzamanlılık (concurrency) düzeltilmiş ortalama örnek benzersizliği."""
    ev = events or []
    if not ev or n_bars <= 0:
        return {"ok": False, "reason": "uniqueness:veri_yok", "live_allowed": False}
    conc = [0] * int(n_bars)
    for e in ev:
        a, b = int(e.get("i", 0)), min(int(e.get("t1", 0)), int(n_bars) - 1)
        for t in range(a, b + 1):
            conc[t] += 1
    total = 0.0
    count = 0
    for e in ev:
        a, b = int(e.get("i", 0)), min(int(e.get("t1", 0)), int(n_bars) - 1)
        if b < a:
            continue
        u = sum(1.0 / conc[t] for t in range(a, b + 1)) / (b - a + 1)
        total += u
        count += 1
    if not count:
        return {"ok": False, "reason": "uniqueness:pencere_yok", "live_allowed": False}
    return {"ok": True, "n_events": count,
            "avg_uniqueness": round(total / count, 6),
            "max_concurrency": max(conc), "live_allowed": False}


def non_overlapping_blocks(events: Any) -> dict[str, Any]:
    """Çakışan etiket aralıklarını birleştir — bağımsız blok sayısı."""
    ev = sorted((events or []), key=lambda e: int(e.get("i", 0)))
    if not ev:
        return {"ok": False, "reason": "blok:veri_yok", "live_allowed": False}
    blocks = 0
    end = -1
    for e in ev:
        a, b = int(e.get("i", 0)), int(e.get("t1", 0))
        if a > end:
            blocks += 1
            end = b
        else:
            end = max(end, b)
    return {"ok": True, "blocks": blocks, "raw_events": len(ev),
            "note": "ham olay sayısı bağımsız kanıt değildir", "live_allowed": False}


def precision_lift(events: Any, approved: Any) -> dict[str, Any]:
    """Meta kapısı precision'ı artırıyor mu? (tek başına GO değildir)"""
    ev = list(events or [])
    ap = np.asarray([bool(x) for x in (approved or [])], dtype=bool)
    if not ev or len(ap) != len(ev) or not ap.any():
        return {"ok": False, "reason": "lift:veri_yok", "live_allowed": False}
    y = np.asarray([1 if e.get("label") == 1 else 0 for e in ev], dtype=int)
    base = float(np.mean(y)) if len(y) else 0.0
    gated = float(np.mean(y[ap])) if int(ap.sum()) else 0.0
    take = float(np.mean(ap))
    return {"ok": True, "base_precision": round(base, 6),
            "meta_precision": round(gated, 6), "take_rate": round(take, 6),
            "lift": round(gated - base, 6), "live_allowed": False}


def audit(events: Any, approved: Any, n_bars: int, *,
          dsr_primary: float = 0.0, dsr_meta: float = 0.0,
          dsr_threshold: float = 0.95) -> dict[str, Any]:
    """Birleşik denetim: precision lift olsa BILE DSR geçmezse NO-GO."""
    lift = precision_lift(events, approved)
    uniq = sample_uniqueness(events, n_bars)
    blocks = non_overlapping_blocks(events)
    p, m = _fin(dsr_primary) or 0.0, _fin(dsr_meta) or 0.0
    go = bool(p >= dsr_threshold and m >= dsr_threshold)
    return {
        "ok": True, "go": go, "verdict": "GO" if go else "NO-GO",
        "lift": lift.get("lift", 0.0) if lift["ok"] else 0.0,
        "avg_uniqueness": uniq.get("avg_uniqueness") if uniq["ok"] else None,
        "independent_blocks": blocks.get("blocks") if blocks["ok"] else None,
        "dsr_primary": p, "dsr_meta": m, "dsr_threshold": dsr_threshold,
        "reason": ("meta-labeling precision filtresidir, alpha kaynağı değildir; "
                   "DSR eşiği geçilmeden karar etkilemez"),
        "live_allowed": False,
    }
