"""ÇOKLU ENSTRÜMAN / ZAMAN DİLİMİ SAĞLAMLIK MATRİSİ — Meta ::HATIRLAT.

Sorun: 13 kontrol yalnızca BTC_TRY 4h üzerinde. Tek enstrüman sonucu genelleme
kanıtı değildir. Bu modül aynı denetimleri 1h/4h/1d ve BTC_TRY/ETH_TRY üzerinde
tekrarlar; hangi hücrenin NO-GO'dan kaçtığını açıkça gösterir.

HARD RULES: emir YOK, ağ YOK (yalnızca mevcut tr_candles veri katmanı),
canlı izin YOK, brüt kâr yok. Yalnızca denetim.
"""

from __future__ import annotations

import math
from typing import Any

SYMBOLS = ("BTC_TRY", "ETH_TRY")
TIMEFRAMES = ("1h", "4h", "1d")


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _cell(symbol: str, timeframe: str, bars: int = 300) -> dict[str, Any]:
    """Tek hücre: veriyi çek, temel denetimleri hesapla, fail-closed raporla."""
    from ui import advanced_market as am
    from ui import alpha_decay as ad
    from ui import capital_preservation as cp
    from ui import cost_regime as cr
    from ui import grid_attribution as ga
    from ui import meta_labeling_audit as ml
    from ui import tr_candles
    try:
        f = tr_candles.fetch(symbol, timeframe, bars)
    except Exception as exc:  # veri katmanı hatası → hücre geçersiz, GO değil
        return {"ok": False, "symbol": symbol, "timeframe": timeframe,
                "reason": f"veri_hatasi:{type(exc).__name__}", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    if f is None or getattr(f, "empty", True) or len(f) < 80:
        return {"ok": False, "symbol": symbol, "timeframe": timeframe,
                "reason": "veri_yok", "go": False, "verdict": "NO-GO",
                "live_allowed": False}
    try:
        c = [float(x) for x in f["Close"].tolist()]
        h = [float(x) for x in f["High"].tolist()]
        low = [float(x) for x in f["Low"].tolist()]
        r = [math.log(c[i] / c[i - 1]) for i in range(1, len(c))]
        side = [0.0] + [1.0 if x > 0 else -1.0 for x in r]
        tb = ml.triple_barrier(c, h, low, side)
        ev = tb.get("events", []) if tb.get("ok") else []
        ap = [e.get("i", 0) % 3 == 0 for e in ev]
        maud = ml.audit(ev, ap, len(c)) if ev else {"verdict": "NO-GO", "ok": False}
        blink = ad.audit([0.0] + [1.0 if x > 0 else -1.0 for x in r], r)
        park = am.parkinson_vol(h, low)
        er = ga.efficiency_ratio(c, 20)
        regs = ga.classify_regimes(er["er"])["regimes"] if er.get("ok") else ["karisik"] * len(c)
        gsim = ga.simulate_grid(c, h, low, regs)
        gaudit = ga.audit(gsim["pnl"], regs) if gsim.get("ok") else {"verdict": "NO-GO"}
        # gözlenen kazanma oranı (etiket +1) ve Kelly
        wins = sum(1 for e in ev if e.get("label") == 1)
        p_obs = wins / len(ev) if ev else 0.0
        cap = cp.audit(p_obs, 1.0, max(park.get("parkinson_vol", 0.01) or 0.01, 1e-6) * 16.0, 506.0)
        worst = "volatil" if "Volume" in f.columns else "yok"
        if worst != "yok":
            creg = cr.regime_series(r, f["Volume"].tolist(), window=40)
            if creg.get("ok"):
                ca = cr.audit(creg)
                worst = ca["worst_multiple"]
        all_no = all(str(x.get("verdict", "NO-GO")) == "NO-GO"
                     for x in (maud, blink, gaudit, cap))
        return {"ok": True, "symbol": symbol, "timeframe": timeframe,
                "bars": len(c), "events": len(ev),
                "independent_blocks": maud.get("independent_blocks"),
                "uniqueness": maud.get("avg_uniqueness"),
                "meta_lift": maud.get("lift"),
                "half_life": blink.get("half_life_bars"),
                "parkinson": park.get("parkinson_vol"),
                "cost_multiple": worst,
                "grid_pnl": gaudit.get("total_pnl"),
                "worst_regime": gaudit.get("worst_regime"),
                "kelly": cap.get("kelly"),
                "all_no_go": bool(all_no), "go": False,
                "verdict": "NO-GO" if all_no else "KONTROL-İSTİSNA",
                "live_allowed": False}
    except Exception as exc:
        return {"ok": False, "symbol": symbol, "timeframe": timeframe,
                "reason": f"hesap_hatasi:{type(exc).__name__}:{str(exc)[:60]}",
                "go": False, "verdict": "NO-GO", "live_allowed": False}


def run_matrix(symbols: Any = None, timeframes: Any = None,
               bars: int = 300) -> dict[str, Any]:
    """Tüm kombinasyonları tara; tek bir hücre bile GO döndürmez."""
    syms = tuple(symbols or SYMBOLS)
    tfs = tuple(timeframes or TIMEFRAMES)
    cells = [_cell(s, t, bars) for s in syms for t in tfs]
    good = [c for c in cells if c["ok"]]
    exceptions = [c for c in cells if not c.get("all_no_go", False)]
    any_go = any(bool(c.get("go")) for c in cells)
    return {"ok": True, "cells": cells, "n_cells": len(cells),
            "n_valid": len(good), "n_exceptions": len(exceptions),
            "any_go": any_go,
            "verdict": "NO-GO" if not any_go and not exceptions else "İNCELENECEK",
            "reason": ("farklı enstrüman/zaman diliminde de aynı sonuç: edge yok"
                       if not exceptions else "bazı hücrelerde kontrol istisnası"),
            "live_allowed": False}


def summarize(matrix: Any) -> dict[str, Any]:
    """Konsol/rapor için kompakt özet."""
    if not matrix.get("ok"):
        return {"ok": False, "reason": "ozet:veri_yok", "live_allowed": False}
    lines = []
    for c in matrix["cells"]:
        if c["ok"]:
            lines.append(f"{c['symbol']}/{c['timeframe']}: NO-GO "
                         f"olay={c['events']} blok={c['independent_blocks']} "
                         f"half_life={c['half_life']} grid={c['grid_pnl']} "
                         f"en_kotu={c['worst_regime']}")
        else:
            lines.append(f"{c['symbol']}/{c['timeframe']}: VERİ-YOK ({c.get('reason')})")
    return {"ok": True, "lines": lines,
            "verdict": matrix["verdict"], "live_allowed": False}
