# -*- coding: utf-8 -*-
"""KANIT ZİNCİRİ DOĞRULAMA — Meta ::DEV61.

Tüm append-only kanıt/arşiv zincirlerini TEK OKUNUR komutla doğrular ve
sonucu rapora yazar. Backtest çalıştırılmaz, emir YOK, `go=False` sabit.
"""
from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Any

from ui import (experiment_log, install_bridge, log_rotation,
                replay_fingerprint)

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "reports" / "KANIT_ZINCIRI_RAPORU.md"


def _check(name: str, fn) -> dict[str, Any]:
    try:
        r = fn()
        ok = bool(r.get("ok"))
        detail = str(r.get("reason", r.get("failed", "")))[:160]
    except Exception as exc:
        ok, detail = False, f"{type(exc).__name__}"
    return {"name": name, "ok": ok, "detail": detail or "doğrulandı"}


def verify() -> dict[str, Any]:
    checks = [
        _check("Append-only arşiv SHA256 zinciri", log_rotation.verify),
        _check("Replay parmak izi", replay_fingerprint.verify),
        _check("Kanıt kayıt defteri güvenliği", experiment_log.audit),
        _check("APK SHA256 manifesti", install_bridge.manifest),
    ]
    failed = [c["name"] for c in checks if not c["ok"]]
    return {"ok": not failed, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "checks": checks, "failed": failed,
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "reason": ("salt okunur bütünlük doğrulaması; çalıştırma YOK, "
                       "GO kararı kullanıcıda, canlı işlem YOK")}


def write_report() -> dict[str, Any]:
    r = verify()
    lines = [
        "# KANIT ZİNCİRİ DOĞRULAMA RAPORU",
        "",
        f"Tarih: {r['checked_at']}",
        f"Karar: {r['verdict']} · `go=False` · `live_allowed=false`",
        f"Genel: {'GEÇTİ' if r['ok'] else 'BAŞARISIZ'}",
        "",
        "| Kontrol | Sonuç | Detay |",
        "|---|---|---|",
    ]
    for c in r["checks"]:
        lines.append(f"| {c['name']} | {'PASS' if c['ok'] else 'FAIL'} | "
                     f"{c['detail'][:90]} |")
    lines.extend(["", r["reason"], ""])
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=REPORT.name + ".", suffix=".tmp",
                               dir=str(REPORT.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, REPORT)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        return {"ok": False, "reason": "rapor_yazilamadi", "verdict": "NO-GO",
                "live_allowed": False}
    return {"ok": r["ok"], "go": False, "verdict": "NO-GO",
            "live_allowed": False, "path": str(REPORT),
            "checks": len(r["checks"]), "failed": r["failed"],
            "reason": "kanıt zinciri raporu yazıldı; çalıştırma YOK"}
