# -*- coding: utf-8 -*-
"""DEĞİŞİKLİK GÜNLÜĞÜ — hangi sürümde hangi kontrol eklendi, geriye dönük iz.

Meta ::HATIRLAT38: 46 kontrol birikince hangi sürümde ne değiştiği kaybolur.
Append-only sürüm kaydı + zaman çizelgesi sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth

CHANGELOG_FILENAME = "changelog.jsonl"
CHANGELOG_PATH: Path | None = None

SEED = (
    {"version": "1.0.0", "date": "2026-11-24",
     "added": ["mirror_sequence", "advanced_market", "observed_signal_gate"],
     "notes": "Ardışık cihaz aynası + ilk 5 gelişmiş özellik"},
    {"version": "1.1.0", "date": "2026-11-24",
     "added": ["meta_labeling_audit", "alpha_decay", "purged_cv", "cost_regime",
               "queue_fill_model", "data_quality", "capital_preservation",
               "grid_attribution"],
     "notes": "NO-GO'yu 13 kontrole çıkaran araştırma turu"},
    {"version": "1.2.0", "date": "2026-11-24",
     "added": ["robustness_matrix", "fee_sensitivity", "independent_audit",
               "stress_test", "parameter_sensitivity", "strategy_comparison",
               "paper_loop", "go_watchdog", "portfolio_diversification",
               "var_cvar", "regime_transitions", "execution_comparison",
               "tax_accounting", "data_provider_comparison", "liquidity_depth"],
     "notes": "Çoklu enstrüman, maliyet, risk ve izleme kontrolleri"},
    {"version": "1.3.0", "date": "2026-11-24",
     "added": ["decision_ledger", "perf_profiler", "backup_recovery",
               "security_audit", "guide_summary", "funding_cost",
               "cycle_robustness", "mobile_view", "dynamic_slippage",
               "action_trace", "model_risk", "scheduled_verify",
               "auto_refresh", "error_isolation", "report_export",
               "training_tour", "feedback_loop", "update_checker",
               "accessibility", "crash_report", "resource_usage"],
     "notes": "Denetim, erişilebilirlik ve kaynak optimizasyonu"},
)


def _path() -> Path:
    return Path(CHANGELOG_PATH) if CHANGELOG_PATH is not None else Path(auth.USERS_DIR) / CHANGELOG_FILENAME


def record(version: str, added: Any, notes: str = "") -> dict[str, Any]:
    if not str(version or "").strip():
        return {"ok": False, "reason": "degisiklik:veri_yok", "live_allowed": False}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"version": str(version), "date": time.strftime("%Y-%m-%d"),
           "added": list(added or []), "notes": str(notes)[:300],
           "ts": time.time(), "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "record": rec, "live_allowed": False}


def timeline(use_seed: bool = True) -> dict[str, Any]:
    entries = list(SEED) if use_seed else []
    p = _path()
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict):
                entries.append(obj)
    total = sum(len(e.get("added", [])) for e in entries)
    return {"ok": True, "entries": entries, "versions": len(entries),
            "total_controls_logged": total, "live_allowed": False}


def audit() -> dict[str, Any]:
    t = timeline()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "versions": t["versions"], "controls": t["total_controls_logged"],
            "reason": ("değişiklik günlüğü geriye dönük denetim sağlar; "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
