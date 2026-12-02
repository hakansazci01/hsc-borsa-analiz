# -*- coding: utf-8 -*-
"""::DEV182 — GÜN SONU NET KÂR PLANI (kağıt üstü, gerçek emir YOK).

Araştırma (2026): kâr, komisyon + spread + kayma DÜŞÜLDÜKTEN SONRA
ölçülür. Beklenti = kazanma olasılığı × ortalama net kazanç − kaybetme
olasılığı × ortalama net kayıp − işlem başına maliyet. Pozisyon büyüklüğü
"kaybedebileceğim tutar" bütçesinden türetilir; hedef getiri ise bu
beklentinin kaç kez tekrarlanacağından türetilir.

Bu modül YALNIZCA plan/analiz üretir. Kesinlikle emir göndermez, GO vermez.
Gerçek hesapta aynı sonucun tekrarlanacağı iddia edilmez.
"""
from __future__ import annotations

import math
from typing import Any

MAX_RISK_FRACTION = 0.02  # araştırma: işlem başına risk üst sınırı (%2)
MIN_SAMPLE = 30  # güvenilir maliyet/beklenti ölçümü için en az işlem


def _num(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def plan(
    starting_capital: Any,
    target_capital: Any,
    *,
    win_rate: Any,
    avg_win_pct: Any,
    avg_loss_pct: Any,
    round_trip_cost_pct: Any,
    risk_fraction: Any = 0.01,
    stop_distance_pct: Any = None,
    min_sample: int = MIN_SAMPLE,
) -> dict[str, Any]:
    """Hedefe giden NET kâr yol haritası. Fail-closed, GO vermez."""
    reasons: list[str] = []
    capital = _num(starting_capital)
    target = _num(target_capital)
    win = _num(win_rate)
    gain = _num(avg_win_pct)
    loss = _num(avg_loss_pct)
    cost = _num(round_trip_cost_pct)
    risk = _num(risk_fraction)
    stop = _num(stop_distance_pct) if stop_distance_pct is not None else None

    if capital is None or capital <= 0:
        reasons.append("başlangıç sermayesi geçerli değil")
    if target is None or target <= 0:
        reasons.append("hedef tutar geçerli değil")
    if win is None or not 0.0 < win < 1.0:
        reasons.append("kazanma oranı 0 ile 1 arasında olmalı")
    if gain is None or gain <= 0:
        reasons.append("ortalama kazanç geçerli değil")
    if loss is None or loss <= 0:
        reasons.append("ortalama kayıp geçerli değil")
    if cost is None or cost < 0:
        reasons.append("maliyet geçerli değil")
    if risk is None or not 0.0 < risk <= MAX_RISK_FRACTION:
        reasons.append(f"risk oranı 0 ile %{MAX_RISK_FRACTION*100:.0f} arasında olmalı")

    if reasons:
        return {"ok": True, "ready": False, "reasons": reasons,
                "verdict": "NO-GO", "go": False, "live_allowed": False,
                "go_evidence_required": True}

    target_return_pct = (target - capital) / capital * 100.0
    # Maliyet her işlemde bir kez ödenir; kazanç/kayıp BRÜT oranlardır.
    expectancy_pct = win * gain - (1.0 - win) * loss - cost
    breakeven_win = (loss + cost) / (gain + loss) if (gain + loss) > 0 else None

    if target <= capital:
        trades_needed = 0
    elif expectancy_pct <= 0:
        trades_needed = None
        reasons.append("maliyet sonrası beklenti sıfır veya negatif — işlem açılmaz")
    else:
        trades_needed = math.ceil(target_return_pct / expectancy_pct)

    required_gross_pct = (
        target_return_pct / trades_needed + cost
        if trades_needed else None
    )
    risk_budget = capital * risk
    if stop is not None and stop > 0:
        position_size = risk_budget / (stop / 100.0)
    else:
        position_size = None  # durak noktası yoksa boyut üretilmez (fail-closed)

    if trades_needed is not None and trades_needed < min_sample:
        reasons.append("örneklem küçük — maliyet/beklenti tahmini güvenilmez")

    ready = not reasons and trades_needed is not None
    return {
        "ok": True,
        "ready": ready,
        "starting_capital": round(capital, 4),
        "target_capital": round(target, 4),
        "target_return_pct": round(target_return_pct, 4),
        "net_expectancy_pct": round(expectancy_pct, 6),
        "breakeven_win_rate": round(breakeven_win, 6) if breakeven_win else None,
        "round_trip_cost_pct": round(cost, 6),
        "risk_fraction": round(risk, 6),
        "risk_budget": round(risk_budget, 4),
        "position_size": round(position_size, 4) if position_size else None,
        "trades_needed": trades_needed,
        "required_gross_edge_pct": (round(required_gross_pct, 6)
                                    if required_gross_pct is not None else None),
        "min_sample": min_sample,
        "reasons": reasons,
        "verdict": "NO-GO",
        "go": False,
        "live_allowed": False,
        "go_evidence_required": True,
    }


def analyze(plan_result: dict[str, Any]) -> dict[str, Any]:
    """Sade Türkçe, teknik detay içermeyen açıklama üretir."""
    p = plan_result or {}
    if not p.get("ready"):
        neden = "; ".join(str(x) for x in p.get("reasons", [])) or "kanıt eksik"
        return {"ok": True, "baslik": "Bugün işlem açılmaz",
                "aciklama": f"Plan hazır değil: {neden}.",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    return {
        "ok": True,
        "baslik": "Kağıt üstü çalışma planı hazır",
        "aciklama": (
            f"Hedef, başlangıç sermayesinin %{p['target_return_pct']:.1f} "
            f"üzerine çıkması. Her işlemde maliyetler düşüldükten sonra "
            f"ortalama %{p['net_expectancy_pct']:.3f} net kâr bekleniyor; "
            f"bu hedefe yaklaşık {p['trades_needed']} işlemle ulaşılabilir. "
            "Bu bir çalışma planıdır, gerçek kazanç garantisi değildir."
        ),
        "verdict": "NO-GO", "go": False, "live_allowed": False,
    }
