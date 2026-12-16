"""2.1 — Ortak yol doğrulaması: path traversal, mutlak yol, sürücü harfi, ayırıcı reddi."""
from __future__ import annotations

import re
from pathlib import Path

_SURUCU = re.compile(r"^[A-Za-z]:")


def guvenli_yol(kok: str | Path, ad: str, izinli_uzantilar: tuple[str, ...] | None = None) -> Path:
    """`ad` yalnız tek dosya adı olabilir; izinli kök dışına çıkarsa ValueError."""
    if not isinstance(ad, str) or not ad.strip():
        raise ValueError("Dosya adı boş olamaz.")
    if "\x00" in ad:
        raise ValueError("Dosya adında geçersiz karakter var.")
    if ".." in ad or ad in (".", ".."):
        raise ValueError("Dosya adında '..' kullanılamaz.")
    if "/" in ad or "\\" in ad:
        raise ValueError("Dosya adında ayırıcı kullanılamaz.")
    if _SURUCU.match(ad) or Path(ad).is_absolute() or ad.startswith("/"):
        raise ValueError("Mutlak yol veya sürücü harfi kabul edilmez.")
    if izinli_uzantilar is not None and Path(ad).suffix.lower() not in izinli_uzantilar:
        raise ValueError("Uzantı izinli değil.")
    kok_p = Path(kok).resolve()
    hedef = (kok_p / ad).resolve()
    try:
        hedef.relative_to(kok_p)
    except ValueError as exc:
        raise ValueError("Hedef izinli kök dışında.") from exc
    if hedef == kok_p:
        raise ValueError("Dosya adı gerekli.")
    return hedef
