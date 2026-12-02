# -*- coding: utf-8 -*-
"""::DEV210 — Hesap bazlı kâr politikası (kağıt üstü, gerçek emir YOK).

Girdiler gerçek bakiyeden ve ölçülmüş kanıttan gelir. Politika iki
koşulla işlem açar: (1) net beklenti maliyeti aşıyor, (2) hedefe
ulaşmak için gereken işlem sayısı gözlenen örneklem içinde.
Aksi halde HOLD (işlem yok). GO vermez.
"""
from __future__ import annotations

import math
from typing import Any


def run(*, capital_try: float, bnb_try_value: float, target_try: float,
        cost_pct: float, net_expectancy_pct: float,
        observed_trades: int, lambda_mult: float = 3.0) -> dict[str, Any]:
    total = float(capital_try) + float(bnb_try_value)
    target = float(target_try)
    cost = float(cost_pct)
    exp = float(net_expectancy_pct)  # zaten komisyon sonrası net
    observed = int(observed_trades)

    reasons: list[str] = []
    if total <= 0 or target <= total:
        reasons.append("hedef geçerli değil")
    if cost < 0:
        reasons.append("maliyet geçerli değil")

    target_return = (target - total) / total * 100.0 if total > 0 else 0.0
    required_gross = lambda_mult * cost  # brüt kenar eşiği (bilgi amaçlı)
    required_net = (lambda_mult - 1) * cost  # net beklenti eşiği
    usable = exp  # girdi zaten net
    needed = (math.ceil(target_return / usable)
              if usable > 0 else None)
    enough = needed is not None and needed <= observed

    if usable <= 0:
        reasons.append("net beklenti maliyeti karşılamıyor")
    if needed is None or not enough:
        reasons.append("gözlenen işlem sayısı hedef için yetersiz")
    if exp < required_net:
        reasons.append(f"net kenar {(lambda_mult-1):g} × maliyet eşiğinin altında")

    allowed = not reasons
    return {
        "ok": True,
        "capital_try": round(total, 2),
        "target_try": round(target, 2),
        "target_return_pct": round(target_return, 4),
        "cost_pct": round(cost, 4),
        "round_trip_cost_try": round(total * cost / 100.0, 2),
        "required_gross_edge_pct": round(required_gross, 4),
        "required_net_edge_pct": round(required_net, 4),
        "net_expectancy_pct": round(usable, 6),
        "trades_needed": needed,
        "observed_trades": observed,
        "decision": "OPEN" if allowed else "HOLD",
        "reasons": reasons,
        "verdict": "NO-GO", "go": False, "live_allowed": False,
    }
