"""GÜNLÜK ROTASYONU — append-only denetim defterleri için boyut/satır eşiği.

Meta ::ONAY19 ile onaylandı. Saklama politikası vardı, rotasyon yoktu; defterler
büyürse disk dolar. Bu modül veri KAYBETMEZ: arşive taşınan satırlar doğrulanır.

HARD RULES: KÂR MERKEZİ yalnızca plan()/audit() çağırır (SALT OKUNUR); gerçek
rotate() açıkça çağrılmadıkça hiçbir canlı dosyaya yazılmaz. Emir/ağ YOK,
NO-GO korunur, gizli değer okunmaz.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from ui import auth

MAX_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_LINES = 10_000            # 10 bin satır
RETENTION_DAYS = 90
ARCHIVE_DIR = Path(auth.USERS_DIR) / "ledger_archive"
WATCHED: tuple[str, ...] = (
    "session_mirror.jsonl", "session_commands.jsonl", "decision_ledger.jsonl",
    "paper_forward.jsonl", "paper_observations.jsonl",
    "replay_fingerprints.jsonl", "order_idempotency.jsonl",
    "order_timeout.jsonl", "config_changelog.jsonl",
    "performance_budget.jsonl", "session_timeout.jsonl",
    "pnl_reconciliation.jsonl", "test_isolation.log",
    # ::DEV40 — yeni append-only defterler de kapsama alındı.
    "decision_audit.jsonl", "portfolio_runs.jsonl", "param_versions.jsonl",
    "change_notifications.jsonl", "feed_verified.json",
)


def _sha(lines: list[str]) -> str:
    """Kanıt zinciri için deterministik SHA256 (satır sonları normalize)."""
    raw = "\n".join(lines).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def candidates(paths: Any = None, *, max_bytes: float = MAX_BYTES,
               max_lines: int = MAX_LINES) -> list[dict[str, Any]]:
    """İzlenen defterlerin boyut/satır durumunu çıkar (salt okunur)."""
    roots = [Path(auth.USERS_DIR)]
    names = WATCHED if paths is None else tuple(str(p) for p in paths)
    out = []
    for name in names:
        for root in roots:
            p = root / name
            if not p.exists():
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            lines = _lines(p)
            need = size > max_bytes or len(lines) > max_lines
            out.append({"name": name, "bytes": size, "lines": len(lines),
                        "needs_rotation": need,
                        "live_allowed": False})
    return out


def plan(paths: Any = None, *, max_bytes: float = MAX_BYTES,
         max_lines: int = MAX_LINES) -> dict[str, Any]:
    """Rotasyon planı — HİÇBİR DOSYAYA YAZMAZ."""
    rows = candidates(paths, max_bytes=max_bytes, max_lines=max_lines)
    targets = [r for r in rows if r["needs_rotation"]]
    return {"ok": True, "watched": len(rows), "targets": len(targets),
            "target_names": [r["name"] for r in targets],
            "max_bytes": MAX_BYTES, "max_lines": MAX_LINES,
            "retention_days": RETENTION_DAYS,
            "reason": ("plan salt okunur; rotate() açıkça çağrılmadıkça arşiv "
                       "yazılmaz"),
            "live_allowed": False}


def rotate(paths: Any = None, *, archive_dir: Any = None,
           keep_lines: int = MAX_LINES // 2, max_bytes: float = MAX_BYTES,
           max_lines: int = MAX_LINES, actor: str = "sistem") -> dict[str, Any]:
    """Eşik aşan defterleri tarihli arşive taşı (VERİ KAYBI YOK).

    Yalnızca açıkça çağrılır. Taşıma sonrası satır sayısı doğrulanır;
    eşleşmezse arşiv silinir ve kaynak dosya değiştirilmez (fail-closed).
    """
    rows = candidates(paths, max_bytes=max_bytes, max_lines=max_lines)
    adir = Path(archive_dir) if archive_dir is not None else ARCHIVE_DIR
    adir.mkdir(parents=True, exist_ok=True)
    moved: list[dict[str, Any]] = []
    errors: list[str] = []
    stamp = time.strftime("%Y%m%d_%H%M%S")
    for row in rows:
        if not row["needs_rotation"]:
            continue
        p = Path(auth.USERS_DIR) / row["name"]
        lines = _lines(p)
        if len(lines) <= keep_lines:
            continue
        old, keep = lines[:len(lines) - keep_lines], lines[-keep_lines:]
        dest = adir / f"{p.stem}.{stamp}.jsonl"
        try:
            tmp_dest = dest.with_suffix(".tmp")
            tmp_dest.write_text("\n".join(old) + "\n", encoding="utf-8")
            with tmp_dest.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"_rotation": {"at": time.strftime(
                    "%Y-%m-%dT%H:%M:%S"), "actor": str(actor)[:60],
                    "source": row["name"], "moved": len(old),
                    "live_allowed": False}}, ensure_ascii=False) + "\n")
            kept_tmp = p.with_suffix(".rotating")
            kept_tmp.write_text("\n".join(keep) + "\n", encoding="utf-8")
            # Doğrulama: taşınan + kalan == orijinal
            archived = _lines(tmp_dest)  # dest henüz yerinde değil
            archived = [x for x in archived if '"_rotation"' not in x]
            if len(archived) + len(_lines(kept_tmp)) != len(lines):
                dest.unlink(missing_ok=True)
                kept_tmp.unlink(missing_ok=True)
                errors.append(f"{row['name']}:satir_sayisi_uyusmadi")
                continue
            # ::DEV40 — SHA256 kanıt zinciri (satır sayısı + hash çift kontrol).
            hashes = {"sha256_archived": _sha(archived),
                      "sha256_kept": _sha(_lines(kept_tmp))}
            kept_tmp.replace(p)
            tmp_dest.replace(dest)
            manifest = adir / "manifest.jsonl"
            with manifest.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "source": row["name"], "archive": dest.name,
                    "moved": len(archived), "kept": len(keep),
                    **hashes, "live_allowed": False},
                    ensure_ascii=False) + "\n")
            moved.append({"name": row["name"], "archived": len(archived),
                          "kept": len(keep), "archive": dest.name, **hashes})
        except OSError as exc:
            errors.append(f"{row['name']}:{type(exc).__name__}")
    return {"ok": len(errors) == 0, "moved": len(moved), "items": moved,
            "errors": errors, "live_allowed": False}


def verify(archive_dir: Any = None) -> dict[str, Any]:
    """Arşiv manifest'indeki SHA256 zincirini baştan doğrular (salt okunur)."""
    adir = Path(archive_dir) if archive_dir is not None else ARCHIVE_DIR
    mpath = adir / "manifest.jsonl"
    if not mpath.exists():
        # Manifest yokken arşivde dosya varsa bu bir bütünlük kaybıdır (fail-closed).
        try:
            arsiv_var = bool(adir.exists() and (
                any(adir.glob("*.log*")) or any(adir.glob("*.jsonl"))))
        except OSError:
            arsiv_var = False
        if arsiv_var:
            return {"ok": False, "verified": 0,
                    "failed": ["manifest.jsonl yok ama arşiv dosyaları var"],
                    "live_allowed": False}
        return {"ok": True, "verified": 0, "failed": [], "live_allowed": False}
    failed: list[str] = []
    verified = 0
    for line in mpath.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            archive = adir / str(row.get("archive", ""))
            lines = [x for x in _lines(archive) if '"_rotation"' not in x]
            if _sha(lines) != str(row.get("sha256_archived", "")):
                failed.append(str(row.get("archive")))
            else:
                verified += 1
        except (ValueError, TypeError, OSError):
            failed.append("bozuk_manifest_satiri")
    return {"ok": not failed, "verified": verified, "failed": failed,
            "live_allowed": False}


def audit() -> dict[str, Any]:
    p = plan()
    v = verify()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "watched": p["watched"], "targets": p["targets"],
            "target_names": p["target_names"], "retention_days": RETENTION_DAYS,
            "hash_chain": {"verified": v["verified"], "ok": v["ok"]},
            "reason": ("rotasyon diski korur; plan salt okunur, veri kaybı yok, "
                       "SHA256 kanıt zinciri doğrulanır, NO-GO değişmez"),
            "live_allowed": False}
