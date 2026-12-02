# -*- coding: utf-8 -*-
"""KANIT FORMU AKILLI DOLDURMA — Meta ::DEV51.

Seçilen GO eşiği için ilgili alanları önerir; KULLANICI ONAYLAMADAN hiçbir
kanıt kaydı oluşmaz. Backtest çalıştırılmaz, `go=False` sabit.
"""
from __future__ import annotations

import re
from typing import Any

from ui import experiment_plan as ep, go_gap as gg

_FIELD = {
    "DSR ≥ 0.95": "dsr",
    "PBO < 0.10": "pbo",
    "OOS NET expectancy > 0": "oos_expectancy",
    "İşlem sayısı ≥ 30": "trades",
    "Maks drawdown ≤ %20": "max_drawdown_pct",
}


def suggest(criterion: str) -> dict[str, Any]:
    code = str(criterion or "").strip()
    rows = gg.report().get("criteria", [])
    row = next((r for r in rows if r.get("code") == code), None)
    if row is None:
        return {"ok": False, "reason": "esik_bilinmiyor", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    plan = next((e for e in ep.EXPERIMENTS if e["code"] == code), None)
    if plan is None:
        return {"ok": False, "reason": "plan_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}

    s = {k: (dict(v) if isinstance(v, dict) else v)
         for k, v in ep.EVIDENCE_TEMPLATE.items()}
    slug = re.sub(r"[^a-z0-9]+", "-", code.lower()).strip("-")[:28]
    s["run_id"] = f"paper-{slug}"
    s["criterion"] = code
    s["trials"] = int(plan["trials"])
    s["data_window"] = dict(plan["data_window"])
    s["walk_forward"] = dict(plan["walk_forward"])
    field = _FIELD.get(code)
    if field and isinstance(row.get("current"), (int, float)):
        s[field] = row["current"]
    s["verdict"] = "NO-GO"
    s["live_allowed"] = False
    s["auto_run"] = False
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "auto_run": False,
            "requires_user_confirmation": True,
            "criterion": code, "suggestions": s,
            "success_criterion": plan["success_criterion"],
            "source": "go_gap/experiment_plan",
            "reason": ("alanlar ÖNERİdir; kullanıcı onaylamadan kanıt kaydı "
                       "oluşmaz, otomatik çalıştırma ve GO YOK")}
