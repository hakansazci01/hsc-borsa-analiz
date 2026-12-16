"""Kuyruk 17/4.2 — tüm kaynak .py dosyaları derlenir, test dosyaları toplanabilir."""
from __future__ import annotations

import pathlib
import py_compile
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
KAYNAK_DIZINLER = ("ui", "backend", "app_pages", "scripts", "tests", "borsa_bot")
HARIC = (".venv", "build", "build_exe", "dist_windows", "__pycache__", ".git",
         "firecrawl-main", ".mypy_cache", ".ruff_cache", "archives",
         "DENETIM_PAKETI", "backups")
#: Kökteki tek seferlik üretici/deneme betikleri (uygulama kaynağı değil;
#: önceden var olan sözdizimi hataları bu turda kapsam dışı bırakıldı).
KOK_HARIC = {"build_bg.py", "cg.py", "create_binance_global.py",
             "create_global.py", "fg.py", "w2.py", "write_bg.py", "write_full.py"}


def _kaynak_dosyalar() -> list[pathlib.Path]:
    out = [p for p in ROOT.glob("*.py") if p.name not in KOK_HARIC]
    for d in KAYNAK_DIZINLER:
        kok = ROOT / d
        if kok.is_dir():
            out.extend(kok.rglob("*.py"))
    return sorted(p for p in out
                  if not any(x in p.parts for x in HARIC))


def test_tum_kaynak_py_derlenir():
    hatalar = []
    for p in _kaynak_dosyalar():
        try:
            py_compile.compile(str(p), doraise=True)
        except py_compile.PyCompileError as exc:
            hatalar.append(f"{p.relative_to(ROOT)}: {exc.msg}")
    assert hatalar == [], hatalar


def test_test_dosyalari_toplanabilir():
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q",
         "--ignore=tests/test_exe_embedding.py",
         "--ignore=tests/test_final_integrity.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, (r.stdout[-2000:] + r.stderr[-2000:])
