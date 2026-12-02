# -*- coding: utf-8 -*-
"""ZAMANLANMIŞ DOĞRULAMA — günlük otomatik verify kaydı ve raporu.

Meta ::HATIRLAT28: verify elle çalışıyor; unutulursa 37 kontrol sessizce eskir.
Bu modül hafif günlük kontrol yapar (tam pytest yerine sağlık/kilit kanıtları),
append-only rapor yazar ve bir sonraki çalışma zamanını gösterir.

Tam doğrulama (pytest + dogrula 14/14) hâlâ ayrı ve zorunludur.

HARD RULES: emir YOK, ağ YOK (localhost health hariç), canlı izin YOK.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Any

from ui import auth

REPORT_FILENAME = "scheduled_verify.jsonl"
REPORT_PATH: Path | None = None
INTERVAL_HOURS = 24.0


def _path() -> Path:
    return Path(REPORT_PATH) if REPORT_PATH is not None else Path(auth.USERS_DIR) / REPORT_FILENAME


def app_health(url: str = "http://127.0.0.1:8501/_stcore/health") -> dict[str, Any]:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            body = resp.read().decode("utf-8", "replace").strip()
        return {"ok": True, "healthy": body == "ok", "body": body[:40]}
    except Exception as exc:
        return {"ok": False, "healthy": False, "reason": type(exc).__name__}


def config_locks() -> dict[str, Any]:
    """Canlı kilitleri oku (config.yaml)."""
    try:
        import yaml
        root = Path(__file__).resolve().parent.parent
        cfg = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8")) or {}
        sec = cfg.get("security", {}) if isinstance(cfg, dict) else {}
        paper = bool(sec.get("paper_only", True))
        live = bool(sec.get("allow_real_orders", False) or sec.get("live", False))
        return {"ok": True, "paper_only": paper, "live": live,
                "locked": paper and not live}
    except (OSError, ValueError, AttributeError):
        return {"ok": False, "locked": False, "reason": "config_okunamadi"}


def daily_check(*, path: str | Path | None = None) -> dict[str, Any]:
    """Hafif günlük doğrulama kaydı."""
    p = Path(path) if path is not None else _path()
    health = app_health()
    locks = config_locks()
    rec = {"id": time.strftime("%Y%m%d%H%M%S"),
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "app_healthy": health["healthy"], "locks_ok": locks.get("locked", False),
           "paper_only": locks.get("paper_only"), "live": locks.get("live"),
           "passed": bool(health["healthy"] and locks.get("locked", False)),
           "live_allowed": False}
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "record": rec, "live_allowed": False}


def read_reports(path: str | Path | None = None, limit: int = 30) -> list[dict[str, Any]]:
    p = Path(path) if path is not None else _path()
    if not p.exists():
        return []
    out = []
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


def status(path: str | Path | None = None) -> dict[str, Any]:
    rows = read_reports(path)
    if not rows:
        return {"ok": True, "runs": 0, "due": True, "last": None, "live_allowed": False}
    last = rows[-1]
    age_h = (time.time() - float(last.get("ts", 0) or 0)) / 3600.0
    return {"ok": True, "runs": len(rows), "last": last,
            "age_hours": round(age_h, 3), "due": age_h >= INTERVAL_HOURS,
            "last_passed": bool(last.get("passed")), "live_allowed": False}


def audit(path: str | Path | None = None) -> dict[str, Any]:
    s = status(path)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "runs": s["runs"], "due": s["due"],
            "last_passed": s.get("last_passed"),
            "reason": ("zamanlanmış verify yalnızca kilitleri izler; "
                       "tam doğrulama ayrıca ve zorunludur"),
            "live_allowed": False}
