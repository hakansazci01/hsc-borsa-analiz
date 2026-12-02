# -*- coding: utf-8 -*-
"""ÇOKLU SEMBOL PAPER PORTFÖY — Meta ::DEV17.

Sembol bazında maliyet SONRASI NET kayıtlarını toplar; ağırlıklı portföy NET'i
ve HODL karşılaştırmasını üretir. Salt okunur toplama, yazma/emir YOK,
NO-GO korunur. GO kanıtı DEĞİLDİR.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth

LEDGER = Path(auth.USERS_DIR) / "portfolio_runs.jsonl"
LEDGER_PATH: Path | None = None


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _rows() -> list[dict[str, Any]]:
    p = _path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _fin(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    x = float(v)
    return x if x == x and abs(x) != float("inf") else None


def record_symbol(symbol: str, *, net: Any, hodl_net: Any = None,
                  gross: Any = None, note: str = "") -> dict[str, Any]:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"symbol": str(symbol).strip().upper()[:20],
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "net": net, "hodl_net": hodl_net, "gross": gross,
           "note": str(note)[:120], "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "symbol": rec["symbol"], "live_allowed": False}


def aggregate() -> dict[str, Any]:
    latest: dict[str, dict[str, Any]] = {}
    for r in _rows():
        sym = str(r.get("symbol") or "")
        if sym:
            latest[sym] = r  # son kayıt kazanır
    items = []
    for sym, r in latest.items():
        net = _fin(r.get("net"))
        if net is None:
            continue
        items.append({"symbol": sym, "net": round(net, 4),
                      "hodl_net": _fin(r.get("hodl_net")),
                      "gross": _fin(r.get("gross")),
                      "at": r.get("at")})
    if not items:
        return {"ok": False, "reason": "portfoy:veri_yok",
                "verdict": "NO-GO", "live_allowed": False}
    weight = 1.0 / len(items)
    net_total = round(sum(x["net"] for x in items) * weight, 4)
    hodl_values = [x["hodl_net"] for x in items if x["hodl_net"] is not None]
    hodl_total = (round(sum(hodl_values) / len(items), 4)
                  if len(hodl_values) == len(items) else None)
    best = max(items, key=lambda x: x["net"])
    return {"ok": True, "verdict": "NO-GO", "go": False,
            "symbols": len(items), "weight": round(weight, 4),
            "net_total": net_total, "hodl_total": hodl_total,
            "best_symbol": best["symbol"], "best_net": best["net"],
            "beats_hodl": bool(hodl_total is not None and net_total > hodl_total),
            "by_symbol": sorted(items, key=lambda x: -x["net"]),
            "reason": ("portföy NET'i maliyet sonrası, eşit ağırlıklı; "
                       "GO kanıtı değildir"),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    a = aggregate()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "symbols": a.get("symbols", 0),
            "net_total": a.get("net_total"), "live_allowed": False}
