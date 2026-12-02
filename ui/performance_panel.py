# -*- coding: utf-8 -*-
"""PERFORMANS BÜTÇESİ PANELİ — Meta ::DEV57.

Son verify süreleri, test sayısı, derleme boyutları ve replay parmak izi
tek ekranda. Salt okunur; GO vermez, emir YOK.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ui import replay_fingerprint as rf

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / ".ai_orchestrator" / "SISTEM_DURUMU.json"
LOG = ROOT / ".ai_orchestrator" / "DENETIM_VE_TEST_LOGU.md"
APK_CANDIDATES = (
    ROOT / "app" / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk",
    Path.home() / "Desktop" / "HSC_APP_PAKETI" / "Android" / "Flutter" /
    "HSC_Borsa_Analiz_Flutter.apk",
    ROOT.parent / "HSC_APP_PAKETI" / "Android" / "Flutter" /
    "HSC_Borsa_Analiz_Flutter.apk",
)
BUDGET = 300


def _apk_path() -> Path | None:
    for candidate in APK_CANDIDATES:
        try:
            if candidate.exists() and candidate.stat().st_size > 0:
                return candidate
        except OSError:
            continue
    return None


def _load_state() -> dict[str, Any]:
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (ValueError, TypeError, OSError):
        return {}


def verify_history(limit: int = 5) -> list[float]:
    try:
        text = LOG.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    values = [float(x) for x in re.findall(r"verify\s+([0-9]+(?:\.[0-9]+)?)\s+sn",
                                           text)]
    return values[-max(1, int(limit)):]


def snapshot() -> dict[str, Any]:
    state = _load_state()
    verification = state.get("verification") or {}
    artifacts = state.get("artifacts") or {}
    pytest_text = str(verification.get("pytest", ""))
    m = re.search(r"(\d+)\s+passed", pytest_text)
    rows = verify_history()
    apk = _apk_path()
    try:
        apk_bytes = apk.stat().st_size if apk is not None else None
    except OSError:
        apk_bytes = None
    last = rf.read(1)
    fingerprint = str(last[-1].get("id", "")) if last else ""
    breaches = sum(1 for x in rows if x > BUDGET)
    return {
        "ok": True, "go": False, "verdict": "NO-GO", "live_allowed": False,
        "budget_seconds": BUDGET,
        "verify_seconds": verification.get("verify_seconds"),
        "verify_history": rows,
        "pytest_count": int(m.group(1)) if m else None,
        "run_all": verification.get("run_all"),
        "dogrula": verification.get("dogrula"),
        "exe_bytes": artifacts.get("exe_bytes"),
        "apk_bytes": apk_bytes,
        "replay_fingerprint": fingerprint,
        "breaches": breaches,
        "reason": ("salt okunur ölçüm paneli; bütçe aşımı kanıttır, "
                   "GO kararı kullanıcıda, canlı işlem YOK"),
    }
