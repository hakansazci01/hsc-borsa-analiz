# -*- coding: utf-8 -*-
"""::DEV — NET EDGE KAPISI + KESİRİLİ KELLY (kâr odaklılık).

Araştırma (2026):
- İşlem maliyeti beklenen getiriyi aşarsa stratejinin edge'i yoktur;
  "az ama yüksek ikna" işlemler, churn'dan üstündür.
- Kelly, edge'in bilindiğini varsayar; örneklem küçükse kesirli Kelly
  (1/4) kullanılır; edge ≤ 0 ise pozisyon sıfırdır.

Bu modül GERÇEK kapanmış işlemlerin maliyet sonrası net sonuçlarını okur.
Edge kanıtlanmadıysa gerçek emir YOK — kaçırılan fırsat zarar değildir,
kanıtsız riske giren sermaye zarardır. Yalnızca okur, emir göndermez.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from ui import fee_guard, kar_tahmini

CONFIG = Path(__file__).resolve().parent.parent / "users" / "net_edge.json"

MIN_TRADES = 10          # edge istatistiği için asgari gerçek işlem
KELLY_PAY = 0.25         # çeyrek Kelly (belirsiz edge için)
MAX_FRACTION = 0.10      # azami sermaye payı (risk kontrolü, kota değil)


def istatistik() -> dict[str, Any]:
    kapali, _ = kar_tahmini._islem_gecmisi()
    nets = [float(r["net_pct"]) for r in kapali]  # komisyon zaten düşülmüş
    n = len(nets)
    if not n:
        return {"ok": False, "n": 0, "reason": "Gerçek kapanmış işlem yok"}
    wins = [x for x in nets if x > 0]
    losses = [abs(x) for x in nets if x <= 0]
    mean = float(np.mean(nets))
    std = float(np.std(nets, ddof=1)) if n > 1 else 0.0
    se = std / math.sqrt(n) if n > 1 else 0.0
    avg_win = float(np.mean(wins)) if wins else 0.0
    avg_loss = float(np.mean(losses)) if losses else 0.0
    payoff = (avg_win / avg_loss) if avg_loss > 0 else 0.0
    wr = len(wins) / n
    return {
        "ok": True, "n": n, "mean_pct": round(mean, 5),
        "ci_low_pct": round(mean - 1.96 * se, 5),
        "se_pct": round(se, 5), "win_rate": round(wr, 4),
        "avg_win_pct": round(avg_win, 5), "avg_loss_pct": round(avg_loss, 5),
        "payoff": round(payoff, 4),
        "komisyon_tur_pct": round(2 * float(fee_guard.live_fees()["taker_pct"]) * 100, 4),
    }


def config() -> dict[str, Any]:
    try:
        d = json.loads(CONFIG.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"enabled": True}
    except (OSError, ValueError):
        return {"enabled": True}


def set_enabled(enabled: bool) -> dict[str, Any]:
    cfg = {"enabled": bool(enabled)}
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return cfg


def karar() -> tuple[bool, str, dict[str, Any]]:
    """Gerçek emir için net edge yeterli mi? (izin, gerekçe, istatistik)."""
    s = istatistik()
    if not config().get("enabled", True):
        return True, "Net edge kapısını siz kapattınız — risk sizde", s
    if not s.get("ok"):
        return False, str(s.get("reason")), s
    if int(s["n"]) < MIN_TRADES:
        return False, (f"Yetersiz örneklem: {s['n']}/{MIN_TRADES} gerçek işlem "
                       "— edge kanıtlanmadı"), s
    if float(s["mean_pct"]) <= 0:
        return False, (f"Net beklenti negatif (%{s['mean_pct']:+.4f}) "
                       "— maliyet sonrası kâr yok"), s
    if float(s["ci_low_pct"]) <= 0:
        return False, (f"Güven aralığı sıfırı geçiyor (alt %{s['ci_low_pct']:+.4f}) "
                       "— edge belirsiz"), s
    return True, (f"Net edge pozitif: %{s['mean_pct']:+.4f}, "
                  f"%95 alt %{s['ci_low_pct']:+.4f}"), s


def kelly_orani() -> float:
    """Çeyrek Kelly oranı; edge yoksa/eksikse 0."""
    izin, _, s = karar()
    if not izin:
        return 0.0
    wr, payoff = float(s["win_rate"]), float(s["payoff"])
    if payoff <= 0:
        return 0.0
    f = (wr * payoff - (1.0 - wr)) / payoff
    return round(min(MAX_FRACTION, max(0.0, f * KELLY_PAY)), 6)


def pozisyon_try(bakiye: float) -> float:
    """Edge'e göre gerçek emir büyüklüğü (komisyon sonrası kâr hedefli)."""
    return round(max(0.0, float(bakiye)) * kelly_orani(), 2)
