# -*- coding: utf-8 -*-
"""::DEV234 — AKILLI YAPTIRIM: istatistikle kademeli kısıt kararı.

Kullanıcı: "teknik yeteneklerini geliştir, akıllı yaptırımlar için
analiz ve istatistiklerini sun."

Bu modül kapanan kurgusal işlemleri sembol bazında ölçer:
- maliyet sonrası net beklenti ve %95 güven aralığı,
- kazanma oranı, kümülatif net, maksimum drawdown,
- ortalama markout (ters seçim göstergesi).

Ölçüme göre kademeli karar: UYARI → KÜÇÜLT → SOĞUT → DURDUR.
Yaptırımlar KAĞIT motora uygulanır; gerçek emir kapısını değiştirmez.
Eşikler kullanıcı tarafından görülür ve ayarlanabilir.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from ui import financial_analytics as fa, order_gate

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"
CONFIG = ROOT / "users" / "akilli_yaptirim.json"

SEVIYELER = ("YOK", "UYARI", "KUCULT", "SOGUT", "DURDUR")
DEFAULT_CONFIG: dict[str, Any] = {
    "enabled": True,
    "min_trades": 6,
    "bad_ci_trades": 15,
    "weak_mean_pct": -0.30,
    "weak_trades": 10,
    "max_drawdown_pct": 5.0,
    "low_win_rate": 0.40,
    # ::DEV — kullanıcı "sınır istemiyorum" dedi: yaptırım BİLGİLENDİRMEdir,
    # motoru durdurmaz. İstatistikler panelde görünmeye devam eder.
    "block_on_stop": False,
}


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            cfg.update({k: v for k, v in saved.items() if k in cfg})
    except (OSError, ValueError):
        pass
    return cfg


def save_config(**kwargs: Any) -> dict[str, Any]:
    cfg = load_config()
    cfg.update({k: v for k, v in kwargs.items() if k in cfg})
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    except OSError:
        pass
    return cfg


def _rows(ledger: Path | None = None) -> list[dict[str, Any]]:
    path = ledger or LEDGER
    try:
        return [json.loads(x) for x in
                path.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []


def _max_dd(returns: list[float]) -> float:
    if not returns:
        return 0.0
    equity = np.cumsum(np.asarray(returns, dtype=float))
    tepe = np.maximum.accumulate(np.concatenate(([0.0], equity)))[1:]
    return float(np.max(tepe - equity)) if len(equity) else 0.0


def symbol_stats(symbol: str, ledger: Path | None = None) -> dict[str, Any]:
    """Tek sembolün maliyet sonrası performans istatistikleri."""
    satis = [r for r in _rows(ledger)
             if r.get("side") == "SAT" and r.get("symbol") == symbol]
    nets = [float(r.get("net_pct", 0)) for r in satis]
    ci = fa.expectancy_ci(nets, cost_pct=0.0)  # net zaten maliyetli
    wins = sum(1 for x in nets if x > 0)
    return {
        "symbol": symbol,
        "trades": len(nets),
        "wins": wins,
        "win_rate": round(wins / len(nets), 4) if nets else 0.0,
        "net_pct": round(float(np.sum(nets)), 6) if nets else 0.0,
        "mean_pct": ci.get("mean_pct"),
        "ci_low": ci.get("low_pct"),
        "ci_high": ci.get("high_pct"),
        "reliable": ci.get("reliable", False),
        "positive_with_confidence": ci.get("positive_with_confidence", False),
        "max_drawdown_pct": round(_max_dd(nets), 6),
        "avg_markout_bps": round(float(np.mean([float(r["markout_bps"])
            for r in satis if r.get("markout_bps") is not None])) , 4)
            if any(r.get("markout_bps") is not None for r in satis) else None,
    }


def classify(stats: dict[str, Any], cfg: dict[str, Any] | None = None) -> tuple[str, str]:
    """İstatistiğe göre kademeli yaptırım kararı + gerekçe."""
    c = cfg or load_config()
    n = int(stats.get("trades", 0))
    if n < int(c["min_trades"]):
        return "YOK", "Örneklem yetersiz — yaptırım uygulanmaz"
    mean = stats.get("mean_pct")
    low, high = stats.get("ci_low"), stats.get("ci_high")
    dd = float(stats.get("max_drawdown_pct", 0))
    wr = float(stats.get("win_rate", 0))
    if (n >= int(c["bad_ci_trades"]) and low is not None and high is not None
            and high < 0):
        return "DURDUR", "Net beklentinin güven aralığı tamamen negatif"
    if mean is not None and mean < float(c["weak_mean_pct"]) and n >= int(c["weak_trades"]):
        return "SOGUT", "Ortalama net beklenti eşik altında"
    if dd > float(c["max_drawdown_pct"]):
        return "KUCULT", "Kümülatif drawdown eşik aştı"
    if wr < float(c["low_win_rate"]):
        return "UYARI", "Kazanma oranı düşük"
    if low is not None and low < 0:
        return "UYARI", "Güven aralığı sıfırı geçiyor"
    return "YOK", "İstatistiksel olarak sorun görünmüyor"


def sanctions(ledger: Path | None = None) -> list[dict[str, Any]]:
    """Tüm semboller için yaptırım kararları (en ağırı önce)."""
    semboller = sorted({str(r.get("symbol")) for r in _rows(ledger)
                        if r.get("symbol")})
    cfg = load_config()
    out: list[dict[str, Any]] = []
    for sembol in semboller:
        s = symbol_stats(sembol, ledger)
        seviye, gerekce = classify(s, cfg)
        out.append({**s, "level": seviye, "reason": gerekce,
                    "paper_only": True, "verdict": "NO-GO", "go": False})
    order = {name: i for i, name in enumerate(SEVIYELER)}
    return sorted(out, key=lambda r: order.get(r["level"], 9), reverse=True)


def filtered_symbols(symbols: list[str], ledger: Path | None = None) -> list[str]:
    """DURDUR yaptırımı olan sembolleri kurgusal motorun dışında bırak."""
    cfg = load_config()
    if not cfg.get("enabled", True) or not cfg.get("block_on_stop", False):
        return list(symbols)  # bilgilendirme modu — motor durmaz
    yasak = {r["symbol"] for r in sanctions(ledger)
             if r["level"] == "DURDUR"}
    return [s for s in symbols if s not in yasak]


def snapshot(ledger: Path | None = None) -> dict[str, Any]:
    rows = sanctions(ledger)
    gate = order_gate.status()
    return {"ok": True, "config": load_config(), "rows": rows,
            "paper_only": bool(gate.get("paper_only")),
            "live_allowed": bool(gate.get("live_allowed")),
            "verdict": "NO-GO", "go": False}
