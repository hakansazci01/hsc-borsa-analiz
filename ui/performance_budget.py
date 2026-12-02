# -*- coding: utf-8 -*-
"""PERFORMANS BÜTÇESİ — render ve verify süresi eşikleri, aşımda uyarı.

Meta ::ONAY16 ile onaylandı. Mevcut ui/perf_profiler yalnızca ölçer; bu modül
ölçülen süreleri bütçeyle karşılaştırır ve aşımı append-only deftere yazar.

Not: Bütçe AŞIMI yalnızca uyarıdır; GO kanıtı DEĞİLDİR. NO-GO korunur.
HARD RULES: emir YOK, ağ YOK (yalnızca mevcut veri katmanı), canlı izin YOK.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth

LEDGER = Path(auth.USERS_DIR) / "performance_budget.jsonl"
LEDGER_PATH: Path | None = None

RENDER_BUDGET_SEC = 5.0     # tek sayfa render hedefi
VERIFY_BUDGET_SEC = 300.0   # dogrula.py tam doğrulama hedefi (5 dk)


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _read(limit: int = 200) -> list[dict[str, Any]]:
    p = _path()
    if not p.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out[-int(limit):]


def budget_for(kind: str = "render") -> float:
    """Bütçe tipi: render veya verify."""
    return VERIFY_BUDGET_SEC if str(kind).lower().startswith("v") else RENDER_BUDGET_SEC


def classify(seconds: Any, kind: str = "render",
             budget_sec: Any = None) -> dict[str, Any]:
    """Tek ölçümü bütçeyle karşılaştır."""
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "butce:veri_yok", "live_allowed": False}
    budget = float(budget_sec) if budget_sec is not None else budget_for(kind)
    if s < 0 or budget <= 0 or not (__import__("math").isfinite(s)):
        return {"ok": False, "reason": "butce:gecersiz", "live_allowed": False}
    over = s > budget
    return {"ok": True, "kind": str(kind), "seconds": round(s, 3),
            "budget_sec": budget, "over": over,
            "ratio": round(s / budget, 3),
            "status": "AŞIM" if over else "İÇİNDE",
            "warning": over, "live_allowed": False}


def record(seconds: Any, kind: str = "render",
           budget_sec: Any = None, *, actor: str = "sistem") -> dict[str, Any]:
    """Ölçümü denetim defterine yaz (append-only)."""
    c = classify(seconds, kind, budget_sec)
    if not c["ok"]:
        return c
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "actor": str(actor)[:60], "kind": c["kind"],
           "seconds": c["seconds"], "budget_sec": c["budget_sec"],
           "over": c["over"], "status": c["status"], "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {**c, "id": rec["at"]}


def audit() -> dict[str, Any]:
    """Bütçe aşımı özeti — uyarı üretir, GO vermez."""
    rows = _read()
    breaches = [r for r in rows if r.get("over") is True]
    last = rows[-1] if rows else {}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "records": len(rows), "breaches": len(breaches),
            "last_status": str(last.get("status", "—")),
            "last_kind": str(last.get("kind", "—")),
            "last_seconds": last.get("seconds", 0.0),
            "reason": ("bütçe aşımı uyarıdır, performans yavaşlamasını görünür "
                       "kılar; NO-GO kararını değiştirmez"),
            "live_allowed": False}
