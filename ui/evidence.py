"""
KANIT TABANLI OLASILIK MOTORU.

Amaç: paneldeki "güven skoru" ve araştırma kararları uydurma/sabit sayılara
değil, GERÇEK işlem sonuçlarına dayansın:

    - maliyet sonrası (net) işlem getirileri
    - Wilson alt sınırı (kazanma oranının güven aralığı)
    - net beklentinin t-statistiği → tek yönlü normalize olasılık
    - örneklem büyüklüğüne göre Bayesian küçültme (shrinkage)

Hiçbir sentetik/sabit "skor" üretilmez. Veri yoksa sonuç BELİRSİZ (confidence 50)
ve `evidence_level="yok"` döner — asla yüksek güven iddiası yapılmaz.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ui.risk_engine import net_trade_returns, round_trip_cost


def wilson_lower(wins: int, n: int, z: float = 1.28) -> float:
    """Kazanma oranının %90 tek yönlü Wilson ALT sınırı (NIST formülü)."""
    if n <= 0:
        return 0.0
    p = float(wins) / n
    den = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, min(1.0, centre - half))


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def trade_evidence(trades: list[dict[str, Any]] | dict[str, Any],
                   risk: dict[str, Any] | None = None) -> dict[str, Any]:
    """Gerçek işlem listesinden net kanıt özeti üretir.

    `trades` doğrudan EXIT işlemleri listesi veya `{"trades": [...]}` olabilir.
    Maliyetler `risk_engine.net_trade_returns` ile bir kez düşülür (çift sayım yok).
    """
    if isinstance(trades, dict):
        trades = list(trades.get("trades") or [])
    pnls = net_trade_returns({"trades": list(trades or [])}, risk)
    n = int(len(pnls))
    if n == 0:
        return {
            "available": False, "n": 0, "wins": 0, "confidence": 50,
            "expectancy_pct": 0.0, "t_stat": 0.0, "p_edge": 0.5,
            "wilson_lower_pct": 0.0, "win_rate_pct": 0.0,
            "cost_pct": round(round_trip_cost(risk) * 100, 3),
            "evidence_level": "yok",
            "reason": "kapanmış işlem yok — güven iddiası üretilemez",
        }

    wins = int(np.sum(pnls > 0))
    exp = float(np.mean(pnls))
    sd = float(np.std(pnls, ddof=1)) if n > 1 else 0.0
    se = sd / math.sqrt(n) if sd > 0 else 0.0
    t = exp / se if se > 0 else 0.0
    # Net beklentinin >0 olma olasılığı (normal yaklaşım, tek yönlü).
    p_edge = _norm_cdf(t) if se > 0 else (1.0 if exp > 0 else 0.5)
    # Küçük örneklemi 0,5'e doğru küçült (n=0→0,5; n=30→%50 ağırlık; n→∞ tam).
    shrink = n / (n + 30.0)
    p_shrunk = 0.5 + (p_edge - 0.5) * shrink
    wl = wilson_lower(wins, n)
    conf = int(round(max(0.0, min(1.0, p_shrunk)) * 100))

    if n < 30 or conf < 60:
        level = "zayıf"
    elif conf < 80:
        level = "orta"
    else:
        level = "güçlü"

    return {
        "available": True,
        "n": n,
        "wins": wins,
        "win_rate_pct": round(100.0 * wins / n, 2),
        "wilson_lower_pct": round(100.0 * wl, 2),
        "expectancy_pct": round(exp * 100, 4),
        "t_stat": round(t, 3),
        "p_edge": round(p_edge, 4),
        "confidence": conf,
        "cost_pct": round(round_trip_cost(risk) * 100, 3),
        "evidence_level": level,
        "basis": "net trades (commission+slippage+spread) + Wilson lower + t-stat",
    }


def research_evidence(rows: list[dict[str, Any]], risk: dict[str, Any] | None = None) -> dict[str, Any]:
    """Gerçek veri araştırmasının satırlarından kanıt özeti üretir.

    `rows`: quant_lab.research() içindeki her (sembol, tf, strateji, parametre)
    kombinasyonunun train/test getiri serilerini içerir. Seçim yanlılığını
    azaltmak için yalnızca en iyi TEK kombinasyonu değil, tüm adayların
    dağılımını da raporlar.
    """
    if not rows:
        return {"available": False, "reason": "araştırma satırı yok"}
    test_exp = np.array([float(r.get("test_exp", 0) or 0) for r in rows], dtype=float)
    train_exp = np.array([float(r.get("train_exp", 0) or 0) for r in rows], dtype=float)
    valid = (train_exp > 0) & (test_exp > 0)
    n = int(len(rows))
    k = int(valid.sum())
    # Birden fazla deneme → Bonferroni style konservatif p.
    share = (k + 1) / (n + 1)
    return {
        "available": True,
        "combinations": n,
        "robust_count": k,
        "robust_share": round(share, 4),
        "median_train_exp_pct": round(float(np.median(train_exp)), 4),
        "median_test_exp_pct": round(float(np.median(test_exp)), 4),
        "best_test_exp_pct": round(float(np.max(test_exp)), 4),
        "selection_bias_caveat": (
            "seçim yanlılığı: en iyi kombinasyon aynı veride seçildi — dokunulmamış holdout değil"
        ),
    }
