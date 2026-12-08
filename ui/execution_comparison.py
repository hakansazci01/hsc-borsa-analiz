"""PİYASA vs LİMİT EMİR — gerçekte hangisi daha iyi doluyor / az kaydırıyor?

Meta ::HATIRLAT13: kuyruk modeli limit varsaydı; piyasa emri karşılaştırması
yapılmadı. Bu modül ikisini aynı brüt sinyal ve rejimde karşılaştırır.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Emir tipi
karşılaştırmasıdır; karar değiştirmez.
"""

from __future__ import annotations

import math
from typing import Any

from ui import adverse_selection as adv
from ui import cost_regime as cr
from ui import queue_fill_model as qf


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def market_net(gross_bps: float, vol_z: float = 0.0, volume_z: float = 0.0,
               participation: float = 0.0, settings: Any = None) -> dict[str, Any]:
    """Piyasa emri: anında dolum, taker komisyonu + spread + rejim kayması."""
    g = _fin(gross_bps)
    if g is None:
        return {"ok": False, "reason": "piyasa:veri_yok", "live_allowed": False}
    cost = cr.regime_cost(vol_z, volume_z, participation, settings)
    net = g - float(cost["round_trip_bps"])
    return {"ok": True, "net_bps": round(net, 4),
            "cost_bps": cost["round_trip_bps"], "fill_probability": 1.0,
            "note": "anında dolum ama taker maliyeti ve kayma",
            "live_allowed": False}


def limit_net(gross_bps: float, queue_ahead: Any, arrival_rate: Any, *,
              cancel_rate: Any = 0.0, horizon_bars: Any = 1.0,
              toxicity: float = 0.5, settings: Any = None) -> dict[str, Any]:
    """Limit emri: dolmaz ise 0; dolarsa maker komisyonu + aleyhe seçim."""
    g = _fin(gross_bps)
    if g is None:
        return {"ok": False, "reason": "limit:veri_yok", "live_allowed": False}
    qf_res = qf.queue_fill_probability(queue_ahead, arrival_rate, cancel_rate, horizon_bars)
    if not qf_res["ok"]:
        return qf_res
    p = float(qf_res["fill_probability"])
    m = cr.fee_model.from_config(settings)
    maker_comm_bps = float(m["maker_commission_pct"]) * 10000.0
    drift = adv.DRIFT_BPS_GROSS * (1.0 + float(toxicity))
    # maker: spread ödemez, 2×komisyon + aleyhe seçim
    per_fill = g - 2.0 * maker_comm_bps + drift
    expected = p * per_fill
    return {"ok": True, "net_bps": round(expected, 4), "fill_probability": p,
            "per_fill_net_bps": round(per_fill, 4),
            "adverse_drift_bps": round(drift, 4),
            "note": "dolmayan emir işlem yapmaz (0), dolan emir aleyhe seçilir",
            "live_allowed": False}


def compare(gross_bps: float, queue_ahead: Any, arrival_rate: Any, *,
            vol_z: float = 0.0, volume_z: float = 0.0,
            cancel_rate: Any = 0.0, horizon_bars: Any = 1.0,
            toxicity: float = 0.5, settings: Any = None) -> dict[str, Any]:
    mk = market_net(gross_bps, vol_z, volume_z, 0.0, settings)
    lm = limit_net(gross_bps, queue_ahead, arrival_rate, cancel_rate=cancel_rate,
                   horizon_bars=horizon_bars, toxicity=toxicity, settings=settings)
    if not (mk["ok"] and lm["ok"]):
        return {"ok": False, "reason": "karsilastirma:veri_yok", "live_allowed": False}
    better = "LIMIT" if lm["net_bps"] > mk["net_bps"] else "PIYASA"
    return {"ok": True, "market": mk, "limit": lm, "better": better,
            "edge_bps": round(abs(lm["net_bps"] - mk["net_bps"]), 4),
            "live_allowed": False}


def audit(gross_bps: float, queue_ahead: Any, arrival_rate: Any, **kw: Any) -> dict[str, Any]:
    c = compare(gross_bps, queue_ahead, arrival_rate, **kw)
    if not c["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "better": c["better"], "edge_bps": c["edge_bps"],
            "market_net": c["market"]["net_bps"], "limit_net": c["limit"]["net_bps"],
            "reason": ("emir tipi seçimi maliyet farkı yaratabilir ama alpha değildir; "
                       "gross<=0 ise hangi tip seçilirse seçilsin NO-GO"),
            "live_allowed": False}
