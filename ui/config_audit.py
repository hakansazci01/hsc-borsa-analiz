# -*- coding: utf-8 -*-
"""YAPILANDIRMA DENETİMİ — hangi ayar canlıyı açabilir, hepsi kapalı mı?

Meta ::HATIRLAT40: canlı bayrakları config'de; tek yanlış ayar NO-GO'yu deler.
Tüm kritik bayrakları tarar ve fail-closed rapor verir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

# Canlıyı açabilecek bayraklar → beklenen güvenli değer
DANGEROUS = {
    "security.allow_real_orders": False,
    "security.withdraw_permission": False,
    "security.paper_live_keys_separate": True,
    "trading.live": False,
    "trading.armed": False,
    "live_trading.enabled": False,
    "live_transition.stage": "paper",
}


def _cfg() -> dict[str, Any]:
    try:
        import yaml
        data = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def scan_flags() -> dict[str, Any]:
    cfg = _cfg()
    rows = []
    for path, expected in DANGEROUS.items():
        parts = path.split(".")
        node: Any = cfg
        for p in parts:
            node = node.get(p, {}) if isinstance(node, dict) else {}
        actual = node if not isinstance(node, dict) else None
        rows.append({"path": path, "expected": expected,
                     "actual": actual, "safe": bool(actual == expected),
                     "defined": actual is not None})
    unsafe = [r for r in rows if not r["safe"]]
    return {"ok": True, "rows": rows, "unsafe": unsafe,
            "locked": not unsafe, "live_allowed": False}


def config_files() -> dict[str, Any]:
    names = ["config.yaml", "settings.yaml", ".env", "config.local.yaml"]
    found = [n for n in names if (ROOT / n).exists()]
    return {"ok": True, "present": found, "live_allowed": False}


def audit() -> dict[str, Any]:
    s = scan_flags()
    f = config_files()
    return {"ok": True, "go": False, "verdict": "NO-GO" if s["locked"] else "İNCELENECEK",
            "flags_checked": len(s["rows"]), "unsafe": [r["path"] for r in s["unsafe"]],
            "config_files": f["present"],
            "reason": ("yanlış yapılandırma canlıyı açabilir; tarama fail-closed, "
                       "karar vermez, NO-GO korunur"),
            "live_allowed": False}
