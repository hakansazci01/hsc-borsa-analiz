# -*- coding: utf-8 -*-
"""BACKTEST SKOR KARTI — benchmark (HODL) + önceki run karşılaştırması.

Meta ::DEV7 + Gemini önerisi: paper-only sistemin ana işi edge'i doğrulamaktır.
Skor kartı yalnızca maliyet SONRASI NET sonuçları kullanır, GO kanıtı DEĞİLDİR.
Emir YOK, ağ YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth, strategy_comparison as sc

LEDGER = Path(auth.USERS_DIR) / "backtest_runs.jsonl"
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


def previous_run(*, run_id: str = "") -> dict[str, Any] | None:
    rows = _rows()
    if run_id:
        for r in reversed(rows):
            if str(r.get("id")) == str(run_id):
                return r
        return None
    return rows[-1] if rows else None


def record_run(run_id: str, *, grid_net: Any, hodl_net: Any,
               verdict: str = "NO-GO", note: str = "") -> dict[str, Any]:
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": str(run_id), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "grid_net": grid_net, "hodl_net": hodl_net,
           "verdict": str(verdict), "note": str(note)[:200],
           "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "live_allowed": False}


def scorecard(close: Any, high: Any, low: Any, regimes: Any,
              *, capital: float = 506.0,
              run_id: str = "") -> dict[str, Any]:
    cmp = sc.compare(close, high, low, regimes, capital=capital)
    if not cmp["ok"]:
        return {"ok": False, "reason": "skor_karti:veri_yok", "live_allowed": False}
    rows = cmp["rows"]
    grid_net = rows["GRID"].get("net")
    hodl_net = rows["HODL"].get("net")
    prior = previous_run(run_id=run_id) if run_id else previous_run()
    prior_grid = prior.get("grid_net") if prior else None
    delta_prior = (round(float(grid_net) - float(prior_grid), 4)
                   if grid_net is not None and prior_grid is not None else None)

    reasons = []
    is_positive_net = grid_net is not None and float(grid_net) > 0
    if not is_positive_net:
        reasons.append("NET<=0: maliyet sonrası kâr yok")
    if not cmp.get("grid_beats_hodl"):
        reasons.append("HODL yenilemedi (beta bile yok)")
    if prior_grid is not None and delta_prior is not None and delta_prior <= 0:
        reasons.append("önceki run'a göre iyileşme yok")

    return {"ok": True, "go": False, "verdict": "NO-GO",
            "grid_net": grid_net, "hodl_net": hodl_net,
            "dca_net": rows["DCA"].get("net"),
            "best": cmp["best"], "best_net": cmp["best_net"],
            "grid_beats_hodl": cmp["grid_beats_hodl"],
            "prior_grid_net": prior_grid, "delta_prior": delta_prior,
            "improved": True if delta_prior is not None and delta_prior > 0 else False,
            "positive_net": is_positive_net, "reasons": reasons,
            "reason": ("skor kartı kıyaslamalı kanıttır; NET>0 ve HODL üstünlüğü "
                       "olsa bile tek başına GO kanıtı değildir"),
            "live_allowed": False}
