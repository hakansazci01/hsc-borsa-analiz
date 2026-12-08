"""MUTABAKAT — karar defteri ile paper ledger arasında tutarlılık.

Meta ::ONAY3 ile onaylandı. Kaynak: QuantMatrix go-live checklist
("startup reconciliation, end-of-day reconciliation").

Bu modül YALNIZCA okur; deftere yazmaz, emir göndermez. tutarsızlık varsa
NO-GO güçlenir; tutarlılık GO kanıtı DEĞİLDİR.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

from ui import auth

USERS = Path(auth.USERS_DIR)
DECISIONS = USERS / "decision_ledger.jsonl"
PAPER = USERS / "paper_forward.jsonl"
OBSERVATIONS = USERS / "paper_observations.jsonl"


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


def _ids(rows: list[dict[str, Any]]) -> set[str]:
    return {str(r.get("id", "")) for r in rows if r.get("id")}


def reconcile(*, decisions: Any = None, paper: Any = None,
              observations: Any = None) -> dict[str, Any]:
    d = list(decisions if decisions is not None else _read(DECISIONS))
    p = list(paper if paper is not None else _read(PAPER))
    o = list(observations if observations is not None else _read(OBSERVATIONS))

    problems: list[str] = []
    d_ids, p_ids = _ids(d), _ids(p)
    if len(d_ids) != len(d):
        problems.append("karar_defteri:duplicate_id")
    if len(p_ids) != len(p):
        problems.append("paper_ledger:duplicate_id")

    # paper işlemi varsa karar kanıtı olmalı (eşleşen id veya zaman penceresi)
    orphan_trades = [x for x in p if str(x.get("id", "")) not in d_ids]
    if orphan_trades:
        problems.append(f"paper_islemi_kararsiz:{len(orphan_trades)}")

    # gözlem sayısı paper işlem sayısından az olamaz (akış mantığı)
    if len(o) < len(p):
        problems.append(f"gozlem_paper_dan_az:{len(o)}<{len(p)}")

    # zaman sırası
    for name, rows in (("karar", d), ("paper", p)):
        ts = [float(r.get("ts", 0) or 0) for r in rows]
        if any(b < a for a, b in itertools.pairwise(ts)):
            problems.append(f"{name}:zaman_sirasi_bozuk")

    clean = not problems
    return {"ok": True, "clean": clean,
            "decisions": len(d), "paper_trades": len(p), "observations": len(o),
            "orphan_trades": len(orphan_trades), "problems": problems,
            "verdict": "NO-GO",
            "reason": ("mutabakat tutarlılık denetimidir; temiz sonuç GO kanıtı değil, "
                       "NO-GO korunur"),
            "live_allowed": False}


def startup_check(**kw: Any) -> dict[str, Any]:
    return reconcile(**kw)


def eod_check(**kw: Any) -> dict[str, Any]:
    return reconcile(**kw)


def audit(**kw: Any) -> dict[str, Any]:
    r = reconcile(**kw)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "clean": r["clean"], "problems": r["problems"],
            "decisions": r["decisions"], "paper_trades": r["paper_trades"],
            "orphan_trades": r["orphan_trades"], "observations": r["observations"],
            "reason": r["reason"], "live_allowed": False}
