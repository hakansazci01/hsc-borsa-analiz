"""1.2 — Sürüm bilgisi: uygulama sürümü, kısa git commit, EXE tarihi,
Python sürümü, çalışma süresi, çalışma klasörünün yalnız adı. Sır/ortam dökümü yok."""
from __future__ import annotations

import platform
import subprocess
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
_BASLANGIC = time.time()
BILINMIYOR = "bilinmiyor"


def _surum(kok: Path) -> str:
    try:
        for s in (kok / "app" / "pubspec.yaml").read_text(encoding="utf-8").splitlines():
            if s.strip().startswith("version:"):
                return s.split(":", 1)[1].strip() or BILINMIYOR
    except OSError:
        pass
    return BILINMIYOR


def _git(kok: Path) -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(kok),
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else BILINMIYOR
    except Exception:  # noqa: BLE001
        return BILINMIYOR


def _exe_tarihi(kok: Path) -> str:
    try:
        p = kok / "dist_windows" / "HSC_Borsa_Analiz.exe"
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))
    except OSError:
        return BILINMIYOR


def bilgi(kok: Path | str | None = None, *, simdi: float | None = None,
          baslangic: float | None = None) -> dict[str, Any]:
    k = Path(kok) if kok is not None else ROOT
    an = time.time() if simdi is None else float(simdi)
    bas = _BASLANGIC if baslangic is None else float(baslangic)
    return {
        "uygulama_surumu": _surum(k),
        "git_commit": _git(k),
        "exe_build_tarihi": _exe_tarihi(k),
        "python_surumu": platform.python_version(),
        "calisma_suresi_sn": round(max(0.0, an - bas), 1),
        "calisma_klasoru": k.name or BILINMIYOR,
    }
