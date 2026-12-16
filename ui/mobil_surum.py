"""1.3 — Mobil sürüm uyumluluğu: TEK sabit kaynak (güncel pubspec, min burada)."""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MIN_DESTEKLENEN = "1.0.0"


def guncel_surum() -> str:
    try:
        for s in (ROOT / "app" / "pubspec.yaml").read_text(encoding="utf-8").splitlines():
            if s.strip().startswith("version:"):
                return s.split(":", 1)[1].strip()
    except OSError:
        pass
    return ""


def _parca(v: Any) -> list[int]:
    return [int(x) if x else 0 for x in re.split(r"[.+]", str(v))
            for x in [re.sub(r"[^0-9]", "", x)]]


def yeni_mi(a: str, b: str) -> bool:
    """a > b sayısal karşılaştırma (eksik parça 0)."""
    pa, pb = _parca(a), _parca(b)
    n = max(len(pa), len(pb))
    for i in range(n):
        x = pa[i] if i < len(pa) else 0
        y = pb[i] if i < len(pb) else 0
        if x != y:
            return x > y
    return False


def uyumluluk(mevcut: str, min_desteklenen: str = MIN_DESTEKLENEN) -> dict[str, Any]:
    if not mevcut or not min_desteklenen:
        return {"uyumlu": True, "uyari": ""}
    if yeni_mi(min_desteklenen, mevcut):
        return {"uyumlu": False,
                "uyari": f"Uygulamanın yeni sürümü gerekli (en az {min_desteklenen})."}
    return {"uyumlu": True, "uyari": ""}
