"""GitHub'a yüklemeden ÖNCE gizli veri taraması (salt okunur).

Değerleri ASLA yazdırmaz; yalnızca dosya + satır + eşleşen kategori üretir.
 amaç: şifre/API anahtarı/token sızdırmadan commit/push yapıldığını kanıtlamak.
"""
from __future__ import annotations
import os

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PATTERNS = [
    ("binance_key", re.compile(r"(?i)(binance|BINANCE).{0,30}(api[_-]?key|secret|api[_-]?secret)")),
    ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("openai_key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}")),
    ("private_block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("bearer", re.compile(r"Bearer\s+[A-Za-z0-9._\-]{30,}")),
    ("secret_assign", re.compile(r"(?i)\b(api_key|api_secret|secret_key|password|passwd|private_key|access_token)\b\s*[:=]\s*['\"][^'\"]{8,}['\"]")),
    ("env_secret", re.compile(r"(?i)^[A-Z_]*(API_KEY|SECRET|PASSWORD|TOKEN)[A-Z_]*\s*=\s*\S{8,}")),
]

SKIP_EXT = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".zip", ".exe",
            ".apk", ".so", ".pdb", ".dll", ".pdf", ".woff", ".woff2", ".ttf"}


def _files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
        creationflags=(0x08000000 if os.name == "nt" else 0))
    paths = []
    for line in out.stdout.splitlines():
        p = ROOT / line
        if p.is_file() and p.suffix.lower() not in SKIP_EXT:
            paths.append(p)
    return paths


def main() -> int:
    bulgular: list[tuple[str, int, str]] = []
    for p in _files():
        try:
            metin = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for no, satir in enumerate(metin.splitlines(), 1):
            for ad, rx in PATTERNS:
                if rx.search(satir):
                    bulgular.append((p.relative_to(ROOT).as_posix(), no, ad))
    print(f"Taranan dosya: {len(_files())} | şüpheli satır: {len(bulgular)}")
    for p, no, ad in bulgular[:80]:
        print(f"  {ad:16} {p}:{no}")
    if len(bulgular) > 80:
        print(f"  ... +{len(bulgular) - 80} satır")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
