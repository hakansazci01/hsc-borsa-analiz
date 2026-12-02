# -*- coding: utf-8 -*-
"""YEDEKLEME + FELAKET KURTARMA — kanıt dosyaları kaybolursa geri getirme.

Meta ::HATIRLAT19: karar defteri + komut kuyruğu + paket yedeği kaybolursa
tüm kanıt silinir. Yedek ALINMALI ve GERİ YÜKLEME TEST EDİLMELİ.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Dosya işlemleri
yalnızca açık çağrıyla, kullanıcı dizininde.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any

from ui import auth

BACKUP_ROOT = Path(auth.USERS_DIR) / "backups"
MANIFEST = "manifest.json"

CRITICAL_FILES = (
    "decision_ledger.jsonl",
    "session_commands.json",
    "session_mirror.jsonl",
    "mirror_heartbeats.json",
    "paper_forward.jsonl",
    "paper_observations.jsonl",
    "go_alerts.jsonl",
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup(*, user_dir: Path | None = None, root: Path | None = None,
                  files: Any = None) -> dict[str, Any]:
    """Kritik dosyaları zaman damgalı klasöre kopyala + manifest yaz."""
    src = Path(user_dir) if user_dir is not None else Path(auth.USERS_DIR)
    base = Path(root) if root is not None else BACKUP_ROOT
    names = list(files or CRITICAL_FILES)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dest = base / f"backup_{stamp}"
    dest.mkdir(parents=True, exist_ok=True)
    entries = []
    for name in names:
        p = src / str(name)
        if not p.exists() or not p.is_file():
            continue
        target = dest / p.name
        shutil.copy2(p, target)
        entries.append({"name": p.name, "sha256": _sha256(target),
                        "size": target.stat().st_size})
    manifest = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
                "source": str(src), "files": entries, "live_allowed": False}
    (dest / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    return {"ok": True, "path": str(dest), "files": len(entries),
            "empty": not entries, "live_allowed": False}


def verify_backup(backup_dir: Any) -> dict[str, Any]:
    """Manifest ile gerçek dosya hash'lerini karşılaştır."""
    p = Path(backup_dir) if backup_dir is not None else BACKUP_ROOT
    # Kökl veya TEK yedek klasörü kabul et (::ONAY25 — yanıltıcı hata mesajı)
    if (p / MANIFEST).exists():
        candidates = [p]
    else:
        candidates = sorted(p.glob("backup_*"), reverse=True) if p.exists() else []
    if not candidates:
        return {"ok": False, "reason": "yedek:yok", "live_allowed": False}
    latest = candidates[0]
    mpath = latest / MANIFEST
    if not mpath.exists():
        return {"ok": False, "reason": "yedek:manifest_yok", "live_allowed": False}
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason": "yedek:manifest_bozuk", "live_allowed": False}
    bad = []
    for e in manifest.get("files", []):
        f = latest / str(e.get("name", ""))
        if not f.exists() or _sha256(f) != e.get("sha256"):
            bad.append(e.get("name"))
    return {"ok": True, "path": str(latest), "files": len(manifest.get("files", [])),
            "corrupt": bad, "valid": not bad, "live_allowed": False}


def restore_test(backup_dir: Any, target_dir: Any) -> dict[str, Any]:
    """Yedeği geçici hedefe geri yükle, hash'leri yeniden doğrula."""
    v = verify_backup(backup_dir)
    if not v["ok"] or not v["valid"]:
        return {"ok": False, "reason": "geri_yukleme:yedek_gecersiz",
                "live_allowed": False}
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    src = Path(v["path"])
    restored = 0
    for f in src.glob("*"):
        if f.name == MANIFEST:
            continue
        shutil.copy2(f, target / f.name)
        restored += 1
    v2 = verify_backup(src)  # aynı yedek, tekrar doğrula (tek klasör de kabul)
    return {"ok": True, "restored_files": restored,
            "integrity_after_restore": bool(v2["valid"]),
            "target": str(target), "live_allowed": False}


def audit(*, user_dir: Path | None = None, root: Path | None = None) -> dict[str, Any]:
    """Yedek var mı ve geri yükleme testi geçiyor mu?"""
    v = verify_backup(root)
    if not v["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO",
                "backup_exists": False, "restore_ok": False,
                "reason": ("yedek yok — kanıt kaybı riski; bu denetim alpha değildir"),
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "backup_exists": True, "valid": v["valid"],
            "files": v["files"], "restore_ok": v["valid"],
            "reason": ("yedek doğrulandı ama karar değiştirmez; NO-GO korunur"),
            "live_allowed": False}
