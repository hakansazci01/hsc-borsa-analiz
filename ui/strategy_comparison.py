"""HODL vs DCA vs GRID — aynı gerçek maliyetlerle karşılaştırma.

Meta ::HATIRLAT6: 18 kontrol gridin kaybettiğini gösterdi ama basit HODL/DCA
aynı maliyetlerle daha mı iyi ölçülmedi. Karşılaştırma olmadan NO-GO tam kapanmaz.

NOT: HODL/DCA üstünlüğü ALPHA değil, BETA'dır (buy-and-hold). Sistem hâlâ
NO-GO; bu modül yalnızca fırsat maliyetini ölçer.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

from ui import fee_sensitivity as fs
from ui import grid_attribution as ga


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _cost(turnovers: int, commission_pct: float = 0.0010) -> float:
    """turnovers kez işlem → toplam maliyet oranı (payda 1)."""
    per = fs.round_trip_bps(commission_pct) / 10000.0
    return float(turnovers) * per


def hodl(close: Any, capital: float = 506.0, commission_pct: float = 0.0010) -> dict[str, Any]:
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    cap = _fin(capital)
    if len(c) < 10 or cap is None or cap <= 0:
        return {"ok": False, "reason": "hodl:veri_yok", "live_allowed": False}
    gross = cap * (c[-1] / c[0] - 1.0)
    cost = cap * _cost(1, commission_pct)
    return {"ok": True, "gross": round(gross, 4), "cost": round(cost, 4),
            "net": round(gross - cost, 4), "turnovers": 1,
            "live_allowed": False}


def dca(close: Any, capital: float = 506.0, n_entries: int = 12,
        commission_pct: float = 0.0010) -> dict[str, Any]:
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    cap = _fin(capital)
    n = int(n_entries)
    if len(c) < n + 5 or cap is None or cap <= 0 or n < 2:
        return {"ok": False, "reason": "dca:veri_yok", "live_allowed": False}
    step = max(1, len(c) // n)
    idx = [min(len(c) - 1, i * step) for i in range(n)]
    per = cap / n
    units = sum(per / c[i] for i in idx)
    final_value = units * c[-1]
    gross = final_value - cap
    cost = cap * _cost(n, commission_pct)
    return {"ok": True, "gross": round(gross, 4), "cost": round(cost, 4),
            "net": round(gross - cost, 4), "entries": n, "turnovers": n,
            "live_allowed": False}


def trend(close: Any, capital: float = 506.0, commission_pct: float = 0.0010,
          *, giris_n: int = 20, cikis_n: int = 10) -> dict[str, Any]:
    """Donchian kanal kırılımı (trend takip): N-bar zirvesi üstü al, M-bar dibi altı sat.

    Long/flat; kaldıraç yok. Maliyet komisyon modelinden düşülür. Emir YOK.
    """
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    cap = _fin(capital)
    g, cn = int(giris_n), int(cikis_n)
    if len(c) < g + cn + 5 or cap is None or cap <= 0 or g < 2 or cn < 2:
        return {"ok": False, "reason": "trend:veri_yok", "live_allowed": False}
    nakit, adet = cap, 0.0
    turnovers = trades = 0
    for i in range(max(g, cn), len(c)):
        if adet == 0.0:
            if c[i] > max(c[i - g:i]):
                adet, nakit = nakit / c[i], 0.0
                turnovers += 1
                trades += 1
        elif c[i] < min(c[i - cn:i]):
            nakit, adet = adet * c[i], 0.0
            turnovers += 1
            trades += 1
    final = nakit + adet * c[-1]
    gross = final - cap
    cost = cap * _cost(turnovers, commission_pct)
    return {"ok": True, "gross": round(gross, 4), "cost": round(cost, 4),
            "net": round(gross - cost, 4), "turnovers": turnovers,
            "trades": trades, "acik": adet > 0.0, "live_allowed": False}


def bollinger(close: Any, capital: float = 506.0, commission_pct: float = 0.0010,
              *, n: int = 20, k: float = 2.0) -> dict[str, Any]:
    """Bollinger ortalamaya dönüş: alt banda değince al, orta bandı geçince sat.

    Long/flat; kaldıraç yok. Maliyet komisyon modelinden düşülür. Emir YOK.
    """
    c = [_fin(x) for x in ([] if close is None else close)]
    c = [x for x in c if x is not None and x > 0]
    cap = _fin(capital)
    ad = int(n)
    if len(c) < ad + 5 or cap is None or cap <= 0 or ad < 5 or float(k) <= 0:
        return {"ok": False, "reason": "bollinger:veri_yok", "live_allowed": False}
    nakit, adet = cap, 0.0
    turnovers = trades = 0
    for i in range(ad - 1, len(c)):
        pencere = c[i - ad + 1:i + 1]   # güncel bar dahil (ileri bakış yok)
        orta = sum(pencere) / ad
        sap = (sum((x - orta) ** 2 for x in pencere) / ad) ** 0.5
        alt, ust = orta - float(k) * sap, orta + float(k) * sap
        if adet == 0.0 and sap > 0 and c[i] <= alt:
            adet, nakit = nakit / c[i], 0.0
            turnovers += 1
            trades += 1
        elif adet > 0.0 and c[i] >= orta:
            nakit, adet = adet * c[i], 0.0
            turnovers += 1
            trades += 1
    final = nakit + adet * c[-1]
    gross = final - cap
    cost = cap * _cost(turnovers, commission_pct)
    return {"ok": True, "gross": round(gross, 4), "cost": round(cost, 4),
            "net": round(gross - cost, 4), "turnovers": turnovers,
            "trades": trades, "acik": adet > 0.0, "live_allowed": False}


def compare(close: Any, high: Any, low: Any, regimes: Any,
            capital: float = 506.0) -> dict[str, Any]:
    """Dört stratejiyi aynı sermaye ve maliyetle karşılaştır."""
    h = hodl(close, capital)
    d = dca(close, capital)
    tr = trend(close, capital)
    bo = bollinger(close, capital)
    from ui import market_maker as _mm

    _mms = _mm.simulate(close, high, low, capital)
    mm = {"ok": _mms["ok"],
          "gross": _mms.get("gross"), "cost": _mms.get("cost"),
          "net": _mms.get("net"), "turnovers": _mms.get("fills")}
    gsim = ga.simulate_grid(close, high, low, regimes, capital=capital)
    grid = {"ok": gsim["ok"],
            "gross": round(gsim["total_pnl"] + gsim["fees"], 4) if gsim["ok"] else None,
            "cost": gsim["fees"] if gsim["ok"] else None,
            "net": gsim["total_pnl"] if gsim["ok"] else None,
            "turnovers": gsim["fills"] if gsim["ok"] else None}
    rows = {"HODL": h, "DCA": d, "GRID": grid, "TREND": tr, "MM": mm,
            "BOLL": bo}
    valid = {k: v["net"] for k, v in rows.items() if v["ok"] and v.get("net") is not None}
    if not valid:
        return {"ok": False, "reason": "karsilastirma:veri_yok", "live_allowed": False}
    best = max(valid, key=valid.get)
    return {"ok": True, "rows": rows, "best": best, "best_net": valid[best],
            "grid_beats_hodl": bool(valid.get("GRID", -1e18) > valid.get("HODL", -1e18)),
            "live_allowed": False}


def audit(close: Any, high: Any, low: Any, regimes: Any) -> dict[str, Any]:
    c = compare(close, high, low, regimes)
    if not c["ok"]:
        return {"ok": False, "reason": "audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "best": c["best"], "best_net": c["best_net"],
            "grid_beats_hodl": c["grid_beats_hodl"],
            "note": "HODL/DCA üstünlüğü beta'dır, alpha değildir",
            "reason": ("grid basit HODL/DCA'ya yeniliyorsa fırsat maliyeti var; "
                       "HODL üstünlüğü de alpha değil, karar değiştirmez"),
            "live_allowed": False}
