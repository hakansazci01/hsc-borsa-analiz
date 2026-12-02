# -*- coding: utf-8 -*-
"""::DEV237 — Grid (ızgara) stratejisi — KAĞIT, maliyet farkındalıklı.

Fiyatın altına/üstüne belirli yüzde aralıklarla alım-satım seviyeleri
dizer; fiyat dalgalandıkça kâr realizasyonu hedefler. Sert tek yönlü
trendlerde envanter birikir — bu risk açıkça ölçülür.

GERÇEK EMİR YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ui import order_gate, scientific


def backtest(prices: list[float], *, cost_pct: float,
             grid_pct: float = 0.5, levels: int = 5,
             per_level: float = 1.0) -> dict[str, Any]:
    """Izgarayı fiyat serisi üzerinde simüle et (long grid)."""
    n = len(prices)
    if n < 100 or grid_pct <= 0 or levels < 1:
        return {"ok": True, "ran": False, "reason": "geçersiz parametre/veri"}
    p = np.asarray(prices, dtype=float)
    merkez = float(p[0])
    seviyeler = [merkez * (1.0 - grid_pct / 100.0 * i)
                 for i in range(levels, 0, -1)]
    seviyeler += [merkez * (1.0 + grid_pct / 100.0 * i)
                  for i in range(1, levels + 1)]
    envanter = 0.0
    nakit = 0.0
    alis = 0
    satis = 0
    gerceklesen: list[float] = []
    onceki = float(p[0])
    for fiyat in p[1:]:
        # Aşağı seviyeyi geçince al, yukarı seviyeyi geçince sat.
        for sev in seviyeler:
            if sev < merkez and onceki > sev >= fiyat and envanter < levels:
                envanter += per_level
                nakit -= per_level * fiyat
                alis += 1
            elif sev > merkez and onceki < sev <= fiyat and envanter > 0:
                miktar = min(per_level, envanter)
                envanter -= miktar
                brüt = miktar * (fiyat - sev)
                gerceklesen.append(brüt - cost_pct / 100.0 * miktar * fiyat)
                nakit += miktar * fiyat
                satis += 1
        onceki = float(fiyat)
    # Açık envanter son fiyattan mark-to-market (gizli zarar kalmasın).
    if envanter > 0:
        son = float(p[-1])
        gerceklesen.append(envanter * (son - merkez)
                           - cost_pct / 100.0 * envanter * son)
    net_try = float(np.sum(gerceklesen))
    return {"ok": True, "ran": True, "alis": alis, "satis": satis,
            "acik_envanter": round(envanter, 6),
            "realize_pct": round(net_try / max(1.0, merkez) * 100.0, 6),
            "returns": gerceklesen}


def evaluate(prices: list[float], *, cost_pct: float,
             grid_pct: float = 0.5, levels: int = 5) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    full = backtest(prices, cost_pct=cost_pct, grid_pct=grid_pct,
                    levels=levels)
    if not full.get("ran"):
        return {**full, "verdict": "NO-GO", "go": False, "live_allowed": False}
    n = len(prices)
    trials = []
    for k in range(2, 6):
        alt = prices[:int(n * k / 6)]
        r = backtest(alt, cost_pct=cost_pct, grid_pct=grid_pct, levels=levels)
        if r.get("ran") and r["returns"]:
            trials.append(np.asarray(r["returns"], dtype=float))
    dsr = scientific.deflated_sharpe(trials) if len(trials) >= 2 else {
        "available": False, "reason": "fold yetersiz"}
    return {"ok": True, "ran": True, "net_pct": full["realize_pct"],
            "alis": full["alis"], "satis": full["satis"],
            "acik_envanter": full["acik_envanter"], "dsr": dsr,
            "cost_pct": round(cost_pct, 4),
            "verdict": "NO-GO", "go": False, "live_allowed": False}
