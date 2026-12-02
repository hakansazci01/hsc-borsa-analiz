"""ADVERSE SELECTION / NEGATIVE DRIFT — maker dolumlarının gerçek maliyeti.

İnternet araştırması kaynakları:
- Albers, Cucuringu, Howison, Shestopaloff (2025), Binance BTC perpetual canlı
  deneyi: 232.897 maker emri, 127.051 dolum, 105.846 iptal. Dolum olasılığı ile
  dolum sonrası getiri arasında **negatif korelasyon**; beklenen ~-0,8 bp,
  rebate sonrası ~-0,3 bp.
- DeLise (2024) "The Negative Drift of a Limit Order Fill" — limit emir dolumları
  aleyhe fiyat hareketiyle çakışır.
- Menkveld (2013) adverse selection; Foucault vd. (2016b) toxic arbitrage.

Bu modül mevcut `grid_research` maker modelinin eksik olan bu.driver ekler.
HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

# Araştırmadan gelen katsayılar (OLS, R²=0.946)
B0, B_NEAR, B_OPP, B_IMB = 0.5649, 0.0159, 0.1013, -0.3166
DRIFT_BPS_GROSS = -0.8      # dolum başına beklenen aleyhe hareket
DRIFT_BPS_NET_REBATE = -0.3  # maker rebate sonrası
MAKER_REBATE_BPS = 0.5       # tipik maker rebate (bp), temkinli


def _finite(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def fill_probability(near_queue: Any, opp_queue: Any) -> dict[str, Any]:
    """OLS: z = b0 + b1*Qnear + b2*Qopp + b3*imb (0..1'e kırpılır)."""
    qn, qo = _finite(near_queue), _finite(opp_queue)
    if qn is None or qo is None or qn < 0 or qo < 0:
        return {"ok": False, "probability": None, "reason": "fill:veri_yok",
                "live_allowed": False}
    total = qn + qo
    imb = (qn - qo) / total if total > 0 else 0.0
    z = B0 + B_NEAR * qn + B_OPP * qo + B_IMB * imb
    z = min(1.0, max(0.0, z))
    return {"ok": True, "probability": round(z, 6), "imbalance": round(imb, 6),
            "note": "düşük near + yüksek opp -> yüksek dolum ama aleyhe seçim",
            "live_allowed": False}


def negative_drift(fills: Any, bps: float = DRIFT_BPS_GROSS) -> dict[str, Any]:
    """Dolum başına aleyhe fiyat hareketinin toplam maliyeti."""
    n = _finite(fills)
    d = _finite(bps)
    if n is None or d is None or n < 0:
        return {"ok": False, "reason": "drift:veri_yok", "live_allowed": False}
    bps_total = n * d
    return {"ok": True, "fills": int(n), "bps_per_fill": d,
            "total_bps": round(bps_total, 4),
            "total_pct": round(bps_total / 100.0, 6),
            "note": "her dolum aleyhe hareketle çakışır — brüt kâr buna dayanamaz",
            "live_allowed": False}


def maker_edge(fill_p: Any, rebate_bps: float = MAKER_REBATE_BPS,
               drift_bps: float = DRIFT_BPS_GROSS) -> dict[str, Any]:
    """Tek maker emrinin beklenen net edge'i (rebate - negative drift)."""
    p = _finite(fill_p)
    if p is None or not (0 <= p <= 1):
        return {"ok": False, "edge_bps": None, "reason": "edge:veri_yok",
                "live_allowed": False}
    expected = p * (rebate_bps + drift_bps)
    return {"ok": True, "fill_probability": p, "rebate_bps": rebate_bps,
            "drift_bps": drift_bps, "edge_bps": round(expected, 6),
            "positive": bool(expected > 0),
            "note": "araştırmada net ~-0,3 bp: tipik maker edge negatif",
            "live_allowed": False}


def corrected_grid_net(net_pct: Any, fills: Any) -> dict[str, Any]:
    """Mevcut grid NET'ini negative drift ile düzelt (daha temkinli)."""
    net, n = _finite(net_pct), _finite(fills)
    if net is None or n is None:
        return {"ok": False, "reason": "duzeltme:veri_yok", "live_allowed": False}
    drag = negative_drift(n)["total_pct"]
    corrected = net + drag  # drag negatif -> net düşer
    return {"ok": True, "original_net_pct": net, "fills": int(n),
            "adverse_drag_pct": drag, "corrected_net_pct": round(corrected, 6),
            "verdict": "NO-GO" if corrected <= 0 else "GO-ADAYI",
            "live_allowed": False}
