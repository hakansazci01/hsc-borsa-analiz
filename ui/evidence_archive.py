# -*- coding: utf-8 -*-
"""DENETİM KANIT ARŞİVİ — Meta ::DEV62.

Dağınık denetim/kanıt raporlarını TEK zip dosyasına toplar ve SHA256
manifest üretir. Salt okunur kaynaklar; çalıştırma YOK, emir YOK, GO YOK.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "reports" / "DENETIM_KANIT_ARSIVI.zip"
SOURCES = (
    "reports/DOGRULAMA_RAPORU.md",
    "reports/KANIT_ZINCIRI_RAPORU.md",
    ".ai_orchestrator/DENETIM_VE_TEST_LOGU.md",
    ".ai_orchestrator/SISTEM_DURUMU.json",
    "HATA_VE_DENETIM_LOGU.md",
    "DURUM_VE_GOREVLER.md",
    "PROJE_ANAYASASI.md",
    "docs/MOBIL_KULLANIM_KILAVUZU.md",
)
MAX_FILES = 40
MAX_BYTES = 8 * 1024 * 1024


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def snapshot() -> dict[str, Any]:
    p = ARCHIVE
    if not p.exists():
        return {"ok": True, "exists": False, "verdict": "NO-GO",
                "live_allowed": False, "reason": "arsiv henuz olusturulmadi"}
    try:
        data = p.read_bytes()
    except OSError:
        return {"ok": False, "exists": True, "reason": "arsiv_okunamadi",
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "exists": True, "path": str(p), "size": len(data),
            "sha256": _sha(data), "verdict": "NO-GO", "live_allowed": False,
            "reason": "arsiv salt okunur; GO karari kullanicioda"}


def build() -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    total = 0
    for rel in SOURCES:
        p = ROOT / rel
        if not p.exists():
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if len(entries) >= MAX_FILES or total + len(data) > MAX_BYTES:
            break
        entries.append({"path": rel, "size": len(data), "sha256": _sha(data)})
        total += len(data)
    if not entries:
        return {"ok": False, "reason": "kanit_dosyasi_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}

    manifest = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "go": False, "verdict": "NO-GO", "live_allowed": False,
        "paper_only": True, "files": entries,
        "chain": _sha(("|".join(e["sha256"] for e in entries)).encode("utf-8")),
    }
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=ARCHIVE.name + ".", suffix=".tmp",
                               dir=str(ARCHIVE.parent))
    try:
        with os.fdopen(fd, "wb") as raw:
            with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("manifest.json",
                            json.dumps(manifest, ensure_ascii=False, indent=2))
                for e in entries:
                    zf.write(ROOT / e["path"], e["path"])
        os.replace(tmp, ARCHIVE)
    except (OSError, zipfile.BadZipFile):
        try:
            os.unlink(tmp)
        except OSError:
            pass
        return {"ok": False, "reason": "arsiv_yazilamadi", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    s = snapshot()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "path": str(ARCHIVE),
            "files": len(entries), "size": s.get("size"),
            "sha256": s.get("sha256"), "chain": manifest["chain"],
            "reason": ("kanit arsivi + SHA256 manifest uretildi; "
                       "calistirma YOK, GO YOK")}
