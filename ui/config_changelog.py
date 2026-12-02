# -*- coding: utf-8 -*-
"""CONFIG DEĞİŞİM DENETİMİ — kim/ne zaman/hangi kritik bayrak değişti.

Meta ::ONAY13 ile onaylandı. Sadece kritik BAŞRAK okunur; gizli değer (anahtar,
token, şifre) ASLA okunmaz/loglanmaz. Salt okunur, emir/ağ YOK, NO-GO.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import yaml

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.yaml"
LEDGER = Path(auth.USERS_DIR) / "config_changelog.jsonl"
LEDGER_PATH: Path | None = None
WATCH_FLAGS = (
    "security.allow_real_orders", "security.withdraw_permission",
    "trading.live", "trading.armed", "live_trading.enabled",
)


def _path() -> Path:
    return Path(LEDGER_PATH) if LEDGER_PATH is not None else LEDGER


def _flag_values(cfg: Any) -> dict[str, bool]:
    out = {}
    for path in WATCH_FLAGS:
        node: Any = cfg
        for part in path.split("."):
            node = node.get(part, {}) if isinstance(node, dict) else {}
        out[path] = bool(node) if not isinstance(node, dict) else False
    return out


def snapshot(*, actor: str = "sistem", path: str | Path | None = None) -> dict[str, Any]:
    """Mevcut config'in hash + kritik bayraklarını kaydet (değiştiyse)."""
    p = Path(path) if path is not None else _path()
    try:
        raw = CONFIG.read_bytes()
        cfg = yaml.safe_load(raw.decode("utf-8")) or {}
    except (OSError, ValueError, UnicodeDecodeError):
        return {"ok": False, "reason": "config_okunamadi", "live_allowed": False}
    h = hashlib.sha256(raw).hexdigest()[:16]
    flags = _flag_values(cfg)
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    last = rows[-1] if rows else {}
    if str(last.get("hash", "")) == h:
        return {"ok": True, "changed": False, "hash": h, "live_allowed": False}
    changed_flags = {k: v for k, v in flags.items()
                     if k in (last.get("flags", {}) or {})
                     and (last["flags"][k] != v)}
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
           "actor": str(actor)[:60], "hash": h, "flags": flags,
           "changed_flags": changed_flags, "live_allowed": False}
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "changed": True, "hash": h,
            "changed_flags": changed_flags, "live_allowed": False}


def history(limit: int = 50) -> list[dict[str, Any]]:
    p = _path()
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


def audit() -> dict[str, Any]:
    rows = history()
    last = rows[-1] if rows else {}
    snap = snapshot()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "snapshots": len(rows), "hash": snap.get("hash"),
            "changed_flags": snap.get("changed_flags", {}),
            "last_actor": last.get("actor", ""),
            "reason": ("config değişim izi güvenlik denetimini güçlendirir; "
                       "gizli değer okunmaz, NO-GO korunur"),
            "live_allowed": False}
