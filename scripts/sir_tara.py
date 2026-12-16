"""Düz metin sır tarayıcı — sırrın KENDİSİ yazılmaz, yalnız dosya:satır ve tür.

İstisnalar (kasıtlı sır/veri yerleri) kodda listelenir: users/, keys/, *.enc,
*.key, ikili/derleme çıktıları. Çıktı rapora/commit'e sızmaz.
"""
from __future__ import annotations

import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARIC_DIZINLER = ("users", "keys", ".git", ".venv", "build", "build_exe",
                  "dist_windows", "backups", "node_modules", "__pycache__",
                  ".cache", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                  ".dart_tool")
HARIC_UZANTILAR = (".enc", ".key", ".pem", ".pfx", ".whl", ".exe", ".dll",
                   ".pyc", ".png", ".jpg", ".zip", ".gz", ".db", ".log")
KURALLAR = (
    ("parola_atama", re.compile(
        r"(?i)\b(password|parola|passwd|pwd)\b\s*[:=]\s*[\"'][^\"']{6,}[\"']")),
    ("api_key", re.compile(
        r"(?i)\b(api[_-]?key|secret[_-]?key|access[_-]?token)\b\s*[:=]\s*"
        r"[\"'][A-Za-z0-9_\-]{12,}[\"']")),
    ("private_key", re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("bearer", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{16,}")),
)
YUKSEK_ENTROPI = re.compile(r"[\"']([A-Za-z0-9+/=_-]{40,})[\"']")


def entropi(s: str) -> float:
    n = len(s)
    if not n:
        return 0.0
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def tara(kok: Path | str | None = None,
         dosyalar: list[Path | str] | None = None) -> list[dict]:
    """Bulgular: [{'dosya','satir','tur'}] — sır değeri ASLA döndürülmez."""
    base = Path(kok) if kok is not None else ROOT
    adaylar = ([Path(x) for x in dosyalar] if dosyalar is not None
               else list(base.rglob("*")))
    out: set[tuple[str, int, str]] = set()
    for p in adaylar:
        if not p.is_file():
            continue
        try:
            rel = p.relative_to(base)
        except ValueError:
            rel = p
        if any(par in HARIC_DIZINLER for par in rel.parts[:-1]):
            continue
        if p.suffix.lower() in HARIC_UZANTILAR:
            continue
        try:
            ham = p.read_bytes()
        except OSError:
            continue
        if b"\x00" in ham[:1024]:
            continue  # ikili
        metin = ham.decode("utf-8", errors="replace")
        for i, satir in enumerate(metin.splitlines(), 1):
            for tur, rx in KURALLAR:
                if rx.search(satir):
                    out.add((str(rel), i, tur))
            for m in YUKSEK_ENTROPI.finditer(satir):
                if entropi(m.group(1)) >= 4.0:
                    out.add((str(rel), i, "yuksek_entropi"))
    return [{"dosya": d, "satir": s, "tur": t} for d, s, t in sorted(out)]


def main() -> int:
    bulgular = tara()
    print(f"bulgu: {len(bulgular)}")
    for b in bulgular:
        print(f"{b['dosya']}:{b['satir']}: {b['tur']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
