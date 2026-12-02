"""GÖZLEMLENEN SİNYAL KAPISI — rejim/Kelly/vol sadece GO olursa karara etki eder.

Kaynak: ajaiupadhyaya/quant-trading (observed signal only, own 4-gate),
Praxis (entropy -> throttle), Quanvers (regime-aware vol targeting).
HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

# Profesyonel sistemlerin 4 kapısı (basitleştirilmiş, fail-closed)
REQUIRED_GATES = ("wf_verified", "dsr_pass", "pbo_pass", "cost_after_positive")


def observed_signal(name: str, value: Any, *, source: str = "advanced_market") -> dict[str, Any]:
    """Sinyali GOzlemlenen olarak kaydet — HICBIR karari degistirmez."""
    return {
        "ok": True, "name": str(name), "value": value, "source": source,
        "mode": "OBSERVED_ONLY", "affects_decision": False,
        "note": "GO kapilari gecilmeden karar etkilemez",
        "live_allowed": False,
    }


def decision_gate(gates: Any) -> dict[str, Any]:
    """4 kapi birden gecmezse karar etkisi RED (fail-closed)."""
    if not isinstance(gates, dict) or not gates:
        return {"ok": False, "go": False, "reason": "gate:veri_yok",
                "live_allowed": False}
    passed = {k: bool(gates.get(k, False)) for k in REQUIRED_GATES}
    go = all(passed.values())
    return {"ok": True, "go": go, "gates": passed,
            "failed": [k for k, v in passed.items() if not v],
            "reason": "" if go else "gate:go_eksik — sinyal observed kalir",
            "live_allowed": False}


def apply_or_observe(signal: dict[str, Any], gate: dict[str, Any],
                     current_decision: str) -> dict[str, Any]:
    """GO yoksa mevcut karar korunur; sinyal yalnizca gozlemlenir."""
    if not gate.get("go"):
        return {"ok": True, "mode": "OBSERVED_ONLY",
                "decision": current_decision, "changed": False,
                "live_allowed": False}
    # GO olsa BILE bu modul karar degistirmez — sadece onay verir.
    return {"ok": True, "mode": "GO_APPROVED", "decision": current_decision,
            "changed": False,
            "note": "GO onayi ayri karar katmaninda uygulanir; burada degisiklik yok",
            "live_allowed": False}
