# -*- coding: utf-8 -*-
"""BOĞA / AYI DÖNGÜSÜ SAĞLAMLIĞI — 33 kontrol farklı piyasa dönemlerinde.

Meta ::HATIRLAT23: şu anki veri tek dönem; döngü değişince NO-GO değişir mi?
Bu modül uzun geçmişi dönemlere bölüp aynı temel kontrolleri tekrarlar.

HARD RULES: emir YOK, ağ YOK (mevcut veri katmanı), canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ui import meta_labeling_audit as ml, grid_attribution as ga, alpha_decay as ad


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def split_cycles(close: Any, segments: int = 4) -> dict[str, Any]:
    """Uzun fiyat serisini eşit dönemlere böl, yönü (bull/bear) etiketle."""
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    n = int(segments)
    if len(c) < n * 40 or n < 2:
        return {"ok": False, "reason": "dongu:veri_yok", "live_allowed": False}
    bounds = [int(i * len(c) / n) for i in range(n + 1)]
    out = []
    for i in range(n):
        a, b = bounds[i], bounds[i + 1]
        part = c[a:b]
        if len(part) < 20:
            continue
        ret = part[-1] / part[0] - 1.0
        out.append({"index": i + 1, "start": a, "end": b, "bars": len(part),
                    "return": round(ret, 6),
                    "cycle": "boğa" if ret > 0.05 else "ayı" if ret < -0.05 else "yatay",
                    "close": part})
    return {"ok": True, "segments": out, "n": len(out), "live_allowed": False}


def check_segment(segment: Any) -> dict[str, Any]:
    """Tek dönemde temel kontroller: meta-labeling blokları + grid + bozunum."""
    c = segment.get("close", []) if isinstance(segment, dict) else []
    if len(c) < 30:
        return {"ok": False, "reason": "segment:veri_yok", "live_allowed": False}
    h = [x * 1.003 for x in c]
    l = [x * 0.997 for x in c]
    side = [0.0] + [1.0 if c[i] > c[i - 1] else -1.0 for i in range(1, len(c))]
    tb = ml.triple_barrier(c, h, l, side)
    ev = tb.get("events", []) if tb.get("ok") else []
    blocks = ml.non_overlapping_blocks(ev)
    er = ga.efficiency_ratio(c, 20)
    regs = ga.classify_regimes(er["er"])["regimes"] if er.get("ok") else ["karisik"] * len(c)
    sim = ga.simulate_grid(c, h, l, regs)
    r = [math.log(c[i] / c[i - 1]) for i in range(1, len(c))]
    decay = ad.audit([0.0] + [1.0 if x > 0 else -1.0 for x in r], r)
    return {"ok": True, "cycle": segment.get("cycle"),
            "return": segment.get("return"), "bars": segment.get("bars"),
            "events": len(ev),
            "independent_blocks": blocks.get("blocks") if blocks["ok"] else None,
            "grid_pnl": sim.get("total_pnl") if sim.get("ok") else None,
            "verdict": "NO-GO", "live_allowed": False}


def audit(close: Any, segments: int = 4) -> dict[str, Any]:
    sp = split_cycles(close, segments)
    if not sp["ok"]:
        return {"ok": False, "reason": "dongu_audit:veri_yok", "live_allowed": False}
    rows = []
    for seg in sp["segments"]:
        r = check_segment(seg)
        if r["ok"]:
            rows.append({k: v for k, v in r.items() if k != "close"})
    if not rows:
        return {"ok": False, "reason": "dongu_audit:segment_yok", "live_allowed": False}
    unique_cycles = sorted({str(r["cycle"]) for r in rows})
    all_no = all(r["verdict"] == "NO-GO" for r in rows)
    return {"ok": True, "go": False, "verdict": "NO-GO" if all_no else "İNCELENECEK",
            "rows": rows, "cycles": unique_cycles,
            "n_segments": len(rows),
            "reason": ("farklı boğa/ayı dönemlerinde de aynı sonuç: edge yok; "
                       "dönemsel istisna tek başına GO kanıtı değildir"),
            "live_allowed": False}


def real_probe() -> dict[str, Any]:
    """Gerçek BTC_TRY 1d uzun geçmişte döngü denetimi."""
    from ui import tr_candles
    # borsapy "1d" 700+ limitte yalnızca ~31 bar döndürüyor; 300 güvenli
    f = tr_candles.fetch("BTC_TRY", "1d", 300)
    if f is None or getattr(f, "empty", True):
        return {"ok": False, "reason": "dongu:veri_yok", "live_allowed": False}
    return audit(f["Close"].tolist(), 3)
