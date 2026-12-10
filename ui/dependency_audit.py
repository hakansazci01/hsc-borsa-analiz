"""BAĞIMLILIK DENETİMİ — sürümler, eksik/bozuk paketler, güncelleme notu.

Meta ::HATIRLAT39: 47 kontrol birçok kütüphaneye dayanıyor; eski kütüphane
sessizce güvenlik açığı bırakır. Çevrimdışı denetim + pip check.

NOT: CVE veritabanı erişimi YOK → online güvenlik taraması ayrıca gerekir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations
import os

import subprocess
import sys
from importlib import metadata
from typing import Any

CRITICAL = ("streamlit", "pandas", "numpy", "PyYAML", "plotly", "PyInstaller")


def installed(limit: int = 200) -> dict[str, Any]:
    """Kurulu paketler + sürümleri (çevrimdışı)."""
    pkgs = {}
    try:
        for dist in metadata.distributions():
            name = dist.metadata.get("Name") or ""
            if name:
                pkgs[name] = dist.version or "?"
    except Exception as exc:
        return {"ok": False, "reason": f"paketler:{type(exc).__name__}",
                "live_allowed": False}
    items = sorted(pkgs.items(), key=lambda x: x[0].lower())
    return {"ok": True, "packages": dict(items[:int(limit)]),
            "count": len(items), "live_allowed": False}


def critical_status() -> dict[str, Any]:
    """Kritik paketlerin varlığı/sürümü."""
    pkgs = installed()
    if not pkgs["ok"]:
        return pkgs
    result = {}
    for name in CRITICAL:
        found = next((v for k, v in pkgs["packages"].items()
                      if k.lower() == name.lower()), None)
        result[name] = found
    missing = [k for k, v in result.items() if v is None]
    return {"ok": True, "versions": result, "missing": missing,
            "healthy": not missing, "live_allowed": False}


def pip_check() -> dict[str, Any]:
    """Bozuk/çakışan bağımlılıkları tespit et (çevrimdışı)."""
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "check"],
                           capture_output=True, text=True, timeout=60, check=False,
                           creationflags=(0x08000000 if os.name == "nt" else 0))
        out = (r.stdout + r.stderr).strip()
        return {"ok": True, "clean": r.returncode == 0,
                "output": out[:500], "live_allowed": False}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "reason": f"pip_check:{type(exc).__name__}",
                "live_allowed": False}


def audit() -> dict[str, Any]:
    cs = critical_status()
    pc = pip_check()
    if not (cs["ok"] and pc["ok"]):
        return {"ok": False, "reason": "bagimlilik_audit:veri_yok", "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "critical_missing": cs["missing"], "pip_clean": pc["clean"],
            "online_cve_scan_needed": True,
            "reason": ("çevrimdışı denetim sürümleri ve bozuk paketleri görür; "
                       "CVE taraması ayrıca gerekir, bu modül karar vermez"),
            "live_allowed": False}
