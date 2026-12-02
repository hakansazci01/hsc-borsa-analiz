# -*- coding: utf-8 -*-
"""REJİM GEÇİŞ MATRİSİ — trend/yatay/karışık geçişleri ve grid ömrü.

Meta ::HATIRLAT11: rejim sınıflaması var ama geçiş olasılığı yok; grid hangi
rejimde ne kadar yaşar bilinmiyor. Bu modül Markov geçiş matrisi ve beklenen
rejim süresi üretir. Risk/mekanizma aracıdır, alpha değildir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

import numpy as np

REGIMES = ("trend", "yatay", "karisik")


def transition_matrix(regimes: Any) -> dict[str, Any]:
    """Empirik Markov geçiş matrisi (causal: yalnızca gözlenen sıra)."""
    seq = [str(x) for x in ([] if regimes is None else regimes)]
    if len(seq) < 20:
        return {"ok": False, "reason": "gecis:veri_yok", "live_allowed": False}
    idx = {r: i for i, r in enumerate(REGIMES)}
    counts = np.zeros((3, 3), dtype=float)
    for a, b in zip(seq, seq[1:]):
        if a in idx and b in idx:
            counts[idx[a], idx[b]] += 1
    mat = np.zeros_like(counts)
    for i in range(3):
        total = counts[i].sum()
        if total > 0:
            mat[i] = counts[i] / total
    observed = sorted(set(seq) & set(idx))
    return {"ok": True, "matrix": mat.round(6).tolist(), "counts": counts.astype(int).tolist(),
            "states": REGIMES, "observed": observed,
            "note": "satır i → sütun j olasılığı", "live_allowed": False}


def expected_duration(regimes: Any) -> dict[str, Any]:
    """Her rejimin ortalama kesintisiz süresi (bar) ve gözlenen oranı."""
    seq = [str(x) for x in ([] if regimes is None else regimes)]
    if len(seq) < 20:
        return {"ok": False, "reason": "sure:veri_yok", "live_allowed": False}
    out = {}
    for r in REGIMES:
        runs = []
        run = 0
        for x in seq:
            if x == r:
                run += 1
            elif run:
                runs.append(run)
                run = 0
        if run:
            runs.append(run)
        out[r] = {"runs": len(runs),
                  "mean_bars": round(float(np.mean(runs)), 3) if runs else 0.0,
                  "max_bars": max(runs) if runs else 0,
                  "share": round(seq.count(r) / len(seq), 6)}
    return {"ok": True, "by_regime": out, "n_bars": len(seq),
            "live_allowed": False}


def expected_lifetime(matrix: Any, start: str = "yatay", adverse: str = "trend",
                      max_steps: int = 200) -> dict[str, Any]:
    """Başlangıç rejiminden aleyhteki rejime ilk geçişe kadar beklenen bar.

    Basit Monte Carlo: geçiş matrisinden rastgele yürüyüş, absorban = adverse.
    """
    if not matrix.get("ok"):
        return {"ok": False, "reason": "omur:matris_yok", "live_allowed": False}
    mat = np.asarray(matrix["matrix"], dtype=float)
    states = list(matrix.get("states", REGIMES))
    if start not in states or adverse not in states:
        return {"ok": False, "reason": "omur:rejim_yok", "live_allowed": False}
    rng = np.random.default_rng(42)
    paths = 3000
    cur = np.full(paths, states.index(start), dtype=int)
    life = np.zeros(paths, dtype=int)
    target = states.index(adverse)
    done = np.zeros(paths, dtype=bool)
    for step in range(int(max_steps)):
        active = ~done
        if not active.any():
            break
        probs = mat[cur]
        uniform = np.full(len(states), 1.0 / len(states))
        nxt = np.array([
            rng.choice(len(states), p=(p / float(np.sum(p)) if float(np.sum(p)) > 0
                                       else uniform))
            for p in probs[active]
        ])
        cur[active] = nxt
        life[active] += 1
        done = done | (cur == target)
    reached = float(np.mean(done))
    return {"ok": True, "start": start, "adverse": adverse,
            "expected_bars": round(float(np.mean(life)), 3),
            "median_bars": int(np.median(life)),
            "reached_share": round(reached, 6),
            "paths": paths, "max_steps": int(max_steps),
            "live_allowed": False}


def audit(regimes: Any) -> dict[str, Any]:
    m = transition_matrix(regimes)
    d = expected_duration(regimes)
    if not (m["ok"] and d["ok"]):
        return {"ok": False, "reason": "gecis_audit:veri_yok", "live_allowed": False}
    life = expected_lifetime(m)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "transition_matrix": m["matrix"],
            "mean_yatay": d["by_regime"]["yatay"]["mean_bars"],
            "mean_trend": d["by_regime"]["trend"]["mean_bars"],
            "expected_lifetime_bars": life.get("expected_bars") if life["ok"] else None,
            "reason": ("rejim geçişleri grid ömrünü açıklar; risk mekanizmasıdır, "
                       "alpha yaratmaz, NO-GO korunur"),
            "live_allowed": False}
