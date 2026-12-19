"""GÜNLÜK Kar/Zarar MUTABAKATI — paper ledger net Kar/Zarar ↔ karar defteri.

Meta ::ONAY12 ile onaylandı. Kaynak: QuantMatrix go-live checklist
("Compare internal Kar/Zarar with broker view", "reconciliation").

Bu sistemde gerçek broker YOK; karşılaştırma paper_forward ledger ile
decision_ledger arasında yapılır. Salt okunur, emir/ağ YOK, NO-GO.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth
from ui import decision_ledger as dl
from ui import paper_forward as pf

LEDGER = Path(auth.USERS_DIR) / "pnl_reconciliation.jsonl"
LEDGER_PATH: Path | None = None


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _read(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def reconcile(*, paper: Any = None, decisions: Any = None,
              day: str = "") -> dict[str, Any]:
    p = list(paper if paper is not None else _read(Path(pf.LEDGER_PATH or
             Path(auth.USERS_DIR) / pf.LEDGER_FILENAME)))
    d = list(decisions if decisions is not None else _read(dl._path()))
    today = str(day or time.strftime("%Y-%m-%d"))
    day_p = [r for r in p if str(r.get("at", "")).startswith(today)
             and str(r.get("status")) == pf.STATUS_COMPLETED]
    net = sum(float(r.get("net_pnl", 0) or 0) for r in day_p)
    day_d = [r for r in d if str(r.get("at", "")).startswith(today)]
    # Karar defterinde "net" alanı varsa topla; yoksa 0 (kanıt eksikliği)
    recorded = sum(float(r.get("net_pnl", r.get("net", 0)) or 0) for r in day_d
                   if isinstance(r.get("net_pnl", r.get("net", 0)), (int, float)))
    diff = round(net - recorded, 6)
    consistent = abs(diff) < 1e-6
    return {"ok": True, "day": today, "paper_trades": len(day_p),
            "decisions": len(day_d), "paper_net": round(net, 6),
            "recorded_net": round(recorded, 6), "diff": diff,
            "consistent": consistent, "verdict": "NO-GO",
            "reason": ("Kar/Zarar mutabakatı denetim güvenilirliğini ölçer; "
                       "tutarlılık GO kanıtı değildir"),
            "live_allowed": False}


def audit(**kw: Any) -> dict[str, Any]:
    return reconcile(**kw)
