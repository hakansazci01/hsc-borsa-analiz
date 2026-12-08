"""GO AÇIK HESAP RAPORU — Meta ::DEV43, ::DEV48 entegrasyonu.

Mevcut kanıtlarla her GO eşiğinin ne kadar eksik olduğunu gösterir.
::DEV48 ile kullanıcının girdiği deney kanıtları ilgili eşiğe bağlanır ve
"kanıt girildi / doğrulanmadı" olarak işaretlenir.

RAPOR GO VERMEZ: `go=False`, `verdict="NO-GO"` sabittir; kanıt girilmiş olsa
bile eşik DOĞRULANMIŞ sayılmaz, karar kullanıcıdadır.
Emir YOK, canlı YOK, secret YOK.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from ui import data_freshness as fresh
from ui import experiment_log as elog
from ui import order_gate
from ui import regression_alerts as rga

ROOT = Path(__file__).resolve().parent.parent

# Eşik → kanıt alanı eşlemesi (criterion alanı boşsa metrikten çıkarılır).
_METRIC = {
    "DSR ≥ 0.95": "dsr",
    "PBO < 0.10": "pbo",
    "OOS NET expectancy > 0": "oos_expectancy",
    "İşlem sayısı ≥ 30": "trades",
    "Maks drawdown ≤ %20": "max_drawdown_pct",
}


def _load(name: str) -> dict[str, Any]:
    try:
        d = json.loads((ROOT / "users" / name).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError, OSError):
        return {}


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    x = float(v)
    return x if math.isfinite(x) else None


def _valid_rows(limit: int = 200) -> list[dict[str, Any]]:
    """Yalnızca paper-only ve NO-GO kanıtlar — diğerleri fail-closed atılır."""
    return [r for r in elog.recent(limit)
            if str(r.get("verdict", "")).upper() == "NO-GO"
            and r.get("live_allowed") is False
            and r.get("auto_run") is False]


def _linked_evidence(code: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    field = _METRIC.get(code)
    matched: list[dict[str, Any]] = []
    for r in rows:
        explicit = str(r.get("criterion") or "").strip()
        if explicit:
            if explicit == code or explicit in code or code in explicit:
                matched.append(r)
        elif field and r.get(field) is not None:
            matched.append(r)
    count = len(matched)
    return {
        "entered": count > 0,
        "count": count,
        "status": ("kanıt girildi / doğrulanmadı" if count else "kanıt yok"),
        "last_at": matched[0].get("at") if matched else None,
    }


def _row(code: str, current: Any, target: Any, passed: bool,
         evidence: str, evidence_state: dict[str, Any]) -> dict[str, Any]:
    c, t = _num(current), _num(target)
    delta = round(t - c, 4) if c is not None and t is not None else None
    return {"code": code, "current": current, "target": target,
            "delta": delta, "pass": bool(passed), "evidence": evidence,
            "user_evidence": evidence_state}


def report() -> dict[str, Any]:
    edge = _load("edge_verdict.json")
    research = _load("research_snapshot.json")
    th = order_gate.EDGE_THRESHOLDS
    dsr = _num(edge.get("dsr", (research.get("dsr") or {}).get("dsr")))
    pbo = _num(edge.get("pbo", (research.get("pbo") or {}).get("pbo")))
    oos = _num(edge.get("oos_expectancy"))
    trades = _num(edge.get("trades"))
    dd = _num(edge.get("max_drawdown_pct"))
    fr = fresh.check()
    reg = rga.analyze()
    reg_codes = [a.get("code") for a in reg.get("alerts", [])]
    ev_rows = _valid_rows()

    codes = [
        ("DSR ≥ 0.95", dsr, th["dsr_min"],
         dsr is not None and dsr >= th["dsr_min"], "edge_verdict/research"),
        ("PBO < 0.10", pbo, th["pbo_max"],
         pbo is not None and pbo < th["pbo_max"], "edge_verdict/research"),
        ("OOS NET expectancy > 0", oos, th["oos_expectancy_min"],
         oos is not None and oos > th["oos_expectancy_min"], "edge_verdict"),
        ("İşlem sayısı ≥ 30", trades, th["min_trades"],
         trades is not None and trades >= th["min_trades"], "edge_verdict"),
        ("Maks drawdown ≤ %20", dd, th["max_drawdown_pct"],
         dd is not None and abs(dd) <= th["max_drawdown_pct"], "edge_verdict"),
        ("Veri taze", fr["evidence"], "TAZE", not fr["stale"], "feed_verified"),
        ("Regresyon alarmı yok", len(reg_codes), 0,
         not reg_codes, "regression_alerts"),
    ]
    rows = [_row(code, cur, target, passed, src,
                 _linked_evidence(code, ev_rows))
            for code, cur, target, passed, src in codes]
    gaps = [r for r in rows if not r["pass"]]
    entered = sum(1 for r in rows if r["user_evidence"]["entered"])
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "criteria": rows,
            "gap_count": len(gaps), "evidence_entered": entered,
            "next_evidence": [r["code"] for r in gaps[:4]],
            "evidence_note": ("kanıt girilmiş eşik doğrulanmış sayılmaz; "
                              "GO kararı kullanıcıda, canlı işlem YOK"),
            "reason": ("açık hesap kanıttır; GO kararı kullanıcıda, "
                       "canlı işlem YOK")}


def audit() -> dict[str, Any]:
    r = report()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "gaps": r["gap_count"], "evidence_entered": r["evidence_entered"],
            "live_allowed": False}
