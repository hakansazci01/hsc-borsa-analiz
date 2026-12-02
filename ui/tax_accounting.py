# -*- coding: utf-8 -*-
"""VERGİ + MUHASEBE — komisyon ve vergi SONRASI gerçek net + beyan yükü.

Meta ::HATIRLAT14: 25 kontrol vergi öncesi nete baktı; vergi sonrası kâr daha
da düşer. Bu modül senaryo analizidir, VERGİ DANIŞMANLIĞI DEĞİLDİR; oran
kullanıcı tarafından belirlenir, varsayılan temkinli üst sınırdır.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import math
from typing import Any

DEFAULT_TAX_RATE = 0.20  # senaryo oranı — yasal tavsiye değil


def _fin(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def after_tax_net(gross_bps: float, cost_bps: float,
                  tax_rate: float = DEFAULT_TAX_RATE,
                  *, losses_deductible: bool = False) -> dict[str, Any]:
    """NET işlem sonucu → vergi sonrası.

    Kârda vergi kesilir; zararda (varsayılan) mahsup edilmez — temkinli.
    """
    g, c, t = (_fin(x) for x in (gross_bps, cost_bps, tax_rate))
    if any(x is None for x in (g, c, t)) or not (0 <= t <= 1):
        return {"ok": False, "reason": "vergi:veri_yok", "live_allowed": False}
    pre = float(g) - float(c)
    tax = max(0.0, pre) * float(t) if pre > 0 or not losses_deductible else pre * float(t)
    post = pre - tax
    return {"ok": True, "pre_tax_bps": round(pre, 4),
            "tax_bps": round(tax, 4), "post_tax_bps": round(post, 4),
            "losses_deductible": bool(losses_deductible),
            "note": "senaryo oranı; yasal tavsiye değil",
            "live_allowed": False}


def annual_liability(results: Any, tax_rate: float = DEFAULT_TAX_RATE) -> dict[str, Any]:
    """Yıllık toplam vergi yükü — sadece pozitif net işlemlerden."""
    items = list(results or [])
    if not items:
        return {"ok": False, "reason": "yillik:veri_yok", "live_allowed": False}
    total = 0.0
    taxable = 0
    for r in items:
        if not isinstance(r, dict):
            continue
        v = after_tax_net(r.get("gross_bps", 0), r.get("cost_bps", 0), tax_rate)
        if v["ok"] and v["pre_tax_bps"] > 0:
            total += v["tax_bps"]
            taxable += 1
    return {"ok": True, "trades": len(items), "taxable_trades": taxable,
            "total_tax_bps": round(total, 4),
            "live_allowed": False}


def reporting_burden(n_trades: int, *, minutes_per_trade: float = 3.0) -> dict[str, Any]:
    """Beyan yükü tahmini (kayıt sayısı + dakika) — otomasyon gereksinimi."""
    n = int(n_trades)
    if n < 0:
        return {"ok": False, "reason": "beyan:veri_yok", "live_allowed": False}
    minutes = n * max(0.0, float(minutes_per_trade))
    return {"ok": True, "trades": n, "records": n * 2,  # alış + satış kaydı
            "estimated_minutes": round(minutes, 1),
            "automation_needed": n > 30,
            "live_allowed": False}


def audit(gross_bps: float, cost_bps: float, n_trades: int,
          tax_rate: float = DEFAULT_TAX_RATE) -> dict[str, Any]:
    """Vergi sonrası net ve beyan yükü — GO üretmez."""
    a = after_tax_net(gross_bps, cost_bps, tax_rate)
    b = reporting_burden(n_trades)
    if not (a["ok"] and b["ok"]):
        return {"ok": False, "reason": "vergi_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "pre_tax_bps": a["pre_tax_bps"], "post_tax_bps": a["post_tax_bps"],
            "tax_bps": a["tax_bps"], "records": b["records"],
            "automation_needed": b["automation_needed"],
            "reason": ("vergi sonrası net vergi öncesinden küçük veya eşittir; "
                       "vergi hesabı alpha değildir, NO-GO korunur"),
            "live_allowed": False}
