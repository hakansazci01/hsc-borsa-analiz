# -*- coding: utf-8 -*-
"""GÜVENLİK DENETİMİ — API anahtarı/gizli bilgi taraması + sızıntı etkisi.

Meta ::HATIRLAT20: anahtarlar kodda mı, sızarsa ne olur? Mevcut
`ui/secret_policy.py` (rotasyon takibi) ve `ui/api_keys.py` (şifreli saklama)
üzerine denetim ekler. Hiçbir gizli değer okunmaz/loglanmaz.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

# Kodda sabit lenmiş olabilecek gizli değer kalıpları (değerleri ASLA loglamayız)
SECRET_PATTERNS = (
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\s*=\s*[\"'][^\"']{8,}[\"']"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{20,}"),
)
ALLOWED_FILES = {"secret_policy.py", "api_keys.py", "security_audit.py", "auth.py"}


def scan_hardcoded_secrets() -> dict[str, Any]:
    """ui/ ve app_pages/ kaynaklarında sabit gizli değer taraması."""
    hits = []
    files = list((ROOT / "ui").glob("*.py")) + list((ROOT / "app_pages").glob("*.py"))
    scanned = 0
    for path in files:
        if path.name.startswith("_") or path.name in ALLOWED_FILES:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        for no, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if any(p.search(line) for p in SECRET_PATTERNS):
                # değeri değil, yeri ve türünü kaydet
                hits.append({"file": path.name, "line": no,
                             "kind": "possible_hardcoded_secret"})
    return {"ok": True, "files_scanned": scanned, "hits": hits,
            "clean": not hits, "live_allowed": False}


def storage_policy() -> dict[str, Any]:
    """Mevcut güvenlik modüllerinin varlığı ve anahtar saklama politikası."""
    checks = {
        "secret_policy_module": (ROOT / "ui" / "secret_policy.py").exists(),
        "api_keys_module": (ROOT / "ui" / "api_keys.py").exists(),
        "auth_module": (ROOT / "ui" / "auth.py").exists(),
        "config_flags_off": False,
    }
    try:
        import yaml
        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}
        sec = cfg.get("security", {}) if isinstance(cfg, dict) else {}
        checks["config_flags_off"] = not bool(
            sec.get("allow_real_orders", False) or sec.get("live", False))
    except (OSError, ValueError, AttributeError):
        checks["config_flags_off"] = False
    return {"ok": True, "checks": checks, "healthy": all(checks.values()),
            "live_allowed": False}


def leak_impact(*, live_enabled: bool = False, paper_only: bool = True) -> dict[str, Any]:
    """Sızıntı senaryosu — canlı kapalıyken saldırganın yapabileceği."""
    if live_enabled or not paper_only:
        return {"ok": True, "severity": "KRITIK",
                "impact": "canlı emir açık — sızan anahtar gerçek para hareketi riski",
                "live_allowed": False}
    return {"ok": True, "severity": "DUSUK",
            "impact": ("paper-only ve allow_real_orders=false — sızan anahtar "
                       "bu sistemden gerçek emir gönderemez; yine de rotasyon gerekir"),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    s = scan_hardcoded_secrets()
    p = storage_policy()
    li = leak_impact()
    clean = bool(s["clean"] and p["healthy"] and li["severity"] == "DUSUK")
    return {"ok": True, "go": False, "verdict": "NO-GO" if clean else "İNCELENECEK",
            "hardcoded_secrets": len(s["hits"]), "policy_healthy": p["healthy"],
            "leak_severity": li["severity"],
            "reason": ("güvenlik denetimi kilitleri doğrular; NO-GO'yu değiştirmez, "
                       "anahtar sızıntısı paper-only sistemde gerçek emir yaratmaz"),
            "live_allowed": False}
