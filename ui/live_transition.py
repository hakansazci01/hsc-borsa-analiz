"""F5 + Kesin Yasaklar — kademeli canlı geçiş kilidi (salt okunur).

HARD RULES: emir YOK, ağ YOK, secret OKUNMAZ/YAZILMAZ, config.yaml'a YAZMA YOK.
Canlı mod varsayılan KAPALIDIR. Bu modül kendi kendine canlıya geçemez:
yazılı karar, insan onayı, aşama kanıtı, imzalı haftalık denetim, edge GO ve
7 günlük inceleme olsa bile ``allowed`` bu depoda daima ``False`` döner.
Karar ve kanıt dosyaları yalnızca OKUNUR; hiçbir dosyaya yazmaz.

Geçiş için gereken tek şey insandır: yazılı karar + iki adımlı onaydan sonra
config.yaml elle değiştirilir. Yazılım bu satırı ASLA kendisi yazmaz.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"
DECISION_FILE = ROOT / "users" / "LIVE_TRANSITION_DECISION.md"
EVIDENCE_FILE = ROOT / "users" / "LIVE_TRANSITION_EVIDENCE.json"

STAGES = ("paper", "min_live", "gradual", "target")
LIVE_STAGES = STAGES[1:]
CONFIRM_ENV = "BOT_LIVE_CONFIRM"


def _env_confirm() -> bool:
    """P0-12 — onay bayrağı TEK okuyucudan (ui.order_gate.canli_bayraklar)."""
    try:
        from ui import order_gate

        return bool(order_gate.canli_bayraklar()["env"]["live_confirm"])
    except Exception:
        return False
DEFAULT_PHRASE = "CANLI-EMIR-ONAYLIYORUM"
DECISION_MARKERS = ("KARAR", "BTC_TRY", "IMZA")


def _read_cfg(path: Path | None = None) -> dict[str, Any]:
    try:
        data = yaml.safe_load((path or CONFIG_PATH).read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _section(cfg: dict[str, Any], name: str) -> dict[str, Any]:
    value = cfg.get(name)
    return value if isinstance(value, dict) else {}


def _read_json(path: Path | None = None) -> dict[str, Any]:
    try:
        data = json.loads((path or EVIDENCE_FILE).read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _read_decision(path: Path | None = None) -> dict[str, Any]:
    """Yazılı karar DOSYASINI okur; içeriği döndürmez (sır/satır sızmaz)."""
    try:
        text = (path or DECISION_FILE).read_text(encoding="utf-8")
    except Exception:
        return {"exists": False, "ok": False, "missing": list(DECISION_MARKERS)}
    upper = text.upper()
    missing = [marker for marker in DECISION_MARKERS if marker not in upper]
    return {"exists": True, "ok": not missing, "missing": missing}


def _evidence_flags(evidence: dict[str, Any], stage: str) -> dict[str, bool]:
    def _sub(name: str) -> dict[str, Any]:
        value = evidence.get(name)
        return value if isinstance(value, dict) else {}

    stage_ev = _sub(stage)
    audit = _sub("weekly_audit")
    edge = _sub("edge_verdict")
    review = _sub("review")
    days = review.get("days", 0)
    try:
        days_ok = float(days) >= 7.0
    except (TypeError, ValueError):
        days_ok = False
    return {
        "stage_evidence": bool(stage_ev.get("evidence")) and bool(stage_ev.get("approved")),
        "signed_weekly_audit": bool(audit.get("signed")),
        "edge_go": bool(edge.get("go")),
        "seven_day_review": bool(review.get("approved")) and days_ok,
    }


def status(
    path: Path | None = None,
    decision_path: Path | None = None,
    evidence_path: Path | None = None,
) -> dict[str, Any]:
    """Aşama + ``allowed`` + ihlaller. ``allowed`` bu depoda daima False."""
    cfg = _read_cfg(path)
    trans = _section(cfg, "live_transition")
    trading = _section(cfg, "trading")
    raw_stage = str(trans.get("stage", "") or "").strip().lower()
    stage = raw_stage if raw_stage in STAGES else "paper"
    live_requested = bool(trading.get("live", False))
    env_confirm = _env_confirm()

    decision = _read_decision(decision_path)
    evidence = _evidence_flags(_read_json(evidence_path), stage)

    violations: list[str] = []
    if not cfg:
        violations.append("config unreadable")
    if raw_stage not in STAGES:
        violations.append("stage invalid")
    if live_requested and stage == "paper":
        violations.append("trading.live=true while stage=paper")
    if bool(trans.get("written_decision_required", True)) and not decision["ok"]:
        violations.append("written decision missing/incomplete")
    if stage in LIVE_STAGES:
        for name, ok in evidence.items():
            if not ok:
                violations.append(f"evidence missing: {name}")

    return {
        "stage": stage,
        "allowed": False,
        "live_requested": live_requested,
        "env_confirm": env_confirm,
        "written_decision_required": bool(trans.get("written_decision_required", True)),
        "written_decision": decision["ok"],
        "evidence": evidence,
        "evidence_complete": bool(all(evidence.values())),
        "violations": violations,
        "reason": (
            "CANLI GEÇİŞ YOK — yazılı karar, aşama kanıtı, imzalı denetim, "
            "edge GO ve 7 günlük inceleme olsa bile otomatik onay yoktur; "
            "config.yaml yalnızca insan tarafından değiştirilir."
        ),
    }


def first_unknown_halt(path: Path | None = None) -> bool:
    """Bilinmeyen durumda dur: bayrak eksik/bozuksa da halt (fail-closed)."""
    trans = _section(_read_cfg(path), "live_transition")
    if "halt_on_first_unknown" not in trans:
        return True
    return bool(trans["halt_on_first_unknown"])


def first_drift_halt(path: Path | None = None) -> bool:
    """Mutabakat sapmasında dur: bayrak eksik/bozuksa da halt (fail-closed)."""
    trans = _section(_read_cfg(path), "live_transition")
    for key in ("halt_on_first_reconciliation_drift", "halt_on_first_drift"):
        if key in trans:
            return bool(trans[key])
    return True


def advance(
    target_stage: str | None = None,
    *,
    approval_phrase: str | None = None,
    env_confirm: str | None = None,
    path: Path | None = None,
    decision_path: Path | None = None,
    evidence_path: Path | None = None,
) -> dict[str, Any]:
    """Aşama ilerletme TALEBİ — hiçbir şey yazmaz, hiçbir şey açmaz.

    Yazılı karar dosyası ve iki adımlı insan onayı zorunludur. Tüm koşullar
    sağlansa bile ``advanced=False`` döner: canlı geçişi yazılım yapamaz.
    """
    st = status(path, decision_path, evidence_path)
    current = st["stage"]
    target = str(target_stage or "").strip().lower()
    cfg = _read_cfg(path)
    phrase = str(_section(cfg, "trading").get("approval_phrase", DEFAULT_PHRASE))
    env_value = ("1" if _env_confirm() else "") if env_confirm is None else env_confirm

    decision = _read_decision(decision_path)
    checks = {
        "target_known": target in STAGES,
        "one_step_only": target in STAGES and STAGES.index(target) == STAGES.index(current) + 1,
        "written_decision": decision["ok"],
        "human_phrase": bool(approval_phrase) and str(approval_phrase).strip().upper() == phrase.strip().upper(),
        "human_env_confirm": env_value == "1",
        "evidence_complete": st["evidence_complete"],
        "gate_allowed": st["allowed"],
    }
    bool(all(checks.values()))
    extra: list[str] = [f"check failed: {name}" for name, ok in checks.items() if not ok]
    return {
        "from": current,
        "to": target,
        "advanced": False,
        "stage_changed": False,
        "config_written": False,
        "live_written": False,
        "ready_for_human": False,
        "checks": checks,
        "violations": st["violations"] + extra,
        "reason": st["reason"] + " İnsanın config.yaml'i elle düzenlemesi gerekir.",
    }
