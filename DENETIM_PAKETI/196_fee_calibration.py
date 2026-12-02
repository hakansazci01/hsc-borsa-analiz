# -*- coding: utf-8 -*-
"""::DEV218 — Maliyet modelini GERÇEK hesap komisyonuna kalibre et.

Araştırma: küçük kâr hedefli botlar limit/maker emirle spread ve kaymayı
öner; maliyet yapısı taker'dan belirgin düşer. Burada üç model karşılaştırılır:
1) mevcut muhafazakâr (config), 2) gerçek komisyon + taker, 3) gerçek
komisyon + maker (limit; dolum garantisi YOK — iyimser varsayım).

Gerçek emir YOK, GO vermez.
"""
from __future__ import annotations

from typing import Any

from ui import binance_tr_bot as bt, cost_aware_strategy as cas, fee_model
from ui import order_gate, trailing_strategy as ts


def account_fees(fetch: Any = None) -> dict[str, float | None]:
    getter = fetch or (lambda p, signed=False: bt._request(p, signed=signed))
    try:
        ok, data = getter("/open/v1/account/spot", signed=True)
        body = (data.get("data") or {}) if ok and isinstance(data, dict) else {}
        taker = float(body.get("takerCommission"))
        maker = float(body.get("makerCommission"))
        return {"taker": taker, "maker": maker}
    except Exception:
        return {"taker": None, "maker": None}


def models(fetch: Any = None) -> dict[str, dict[str, Any]]:
    cfg = fee_model.from_config()
    fees = account_fees(fetch)
    spread = float(cfg.get("spread_pct", 0.001))
    slip = float(cfg.get("slippage_pct", 0.001))
    out: dict[str, dict[str, Any]] = {
        "config_conservative": {
            "cost_pct": float(cfg.get("round_trip_taker_pct", 0)) * 100,
            "note": "mevcut model: %0.15 komisyon + spread + 2x kayma",
        },
    }
    if fees["taker"] is not None and fees["maker"] is not None:
        out["real_taker"] = {
            "cost_pct": (2 * fees["taker"] + spread + 2 * slip) * 100,
            "note": "gerçek komisyon + spread + kayma",
        }
        out["real_maker"] = {
            "cost_pct": 2 * fees["maker"] * 100,
            "note": "limit/maker: spread ve kayma YOK sayılır — iyimser, dolum garanti değil",
        }
    return out


def compare(prices: list[float], fetch: Any = None) -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "gerçek emir yolu açık",
                "verdict": "NO-GO", "live_allowed": False, "go": False}
    results = {}
    for name, model in models(fetch).items():
        r = cas.evaluate(prices, cost_pct=model["cost_pct"], lam=2.0,
                         folds=8)
        candidates = r.get("candidates") or {}
        best_name, best = max(
            candidates.items(),
            key=lambda kv: float(kv[1].get("net_pct") or -1e9),
            default=("", {}))
        results[name] = {
            "cost_pct": round(model["cost_pct"], 4),
            "note": model["note"],
            "ran": r.get("ran"),
            "best_family": best_name,
            "net_pct": best.get("net_pct"),
            "trades": best.get("trades"),
            "dsr": (r.get("dsr") or {}).get("dsr"),
            "pbo": (r.get("pbo") or {}).get("pbo"),
        }
    return {"ok": True, "ran": True, "results": results,
            "fees": account_fees(fetch),
            "verdict": "NO-GO", "go": False, "live_allowed": False}
