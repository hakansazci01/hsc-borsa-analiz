"""Yedek ikinci kopya: en son (veya seçilen) yedek dosyasını hedefe kopyala.

- Kopya sonrası SHA-256 karşılaştırılır; uyuşmazsa hata.
- Hedefte aynı ad varsa önce ``.eski`` olarak saklanır.
- Kaynak/hedef aynı diskteyse UYARIR ama engellemez.
- Rapor ``users/yedek_kopya_gecmisi.jsonl`` dosyasına eklenir (sır yok).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
GECMIS = ROOT / "users" / "yedek_kopya_gecmisi.jsonl"


def sha256(p: Path | str) -> str:
    h = hashlib.sha256()
    with Path(p).open("rb") as fh:
        for parca in iter(lambda: fh.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def son_yedek(kaynak: Path | str) -> Path | None:
    """En yeni ``backup_*`` klasöründeki en yeni dosya."""
    adaylar = sorted((p for p in Path(kaynak).glob("backup_*") if p.is_dir()),
                     key=lambda p: p.name, reverse=True)
    if not adaylar:
        return None
    dosyalar = [x for x in adaylar[0].rglob("*") if x.is_file()]
    return max(dosyalar, key=lambda x: x.stat().st_mtime) if dosyalar else None


def _gecmis_yaz(yol: Path | str, row: dict[str, Any]) -> None:
    p = Path(yol)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(p), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass


def kopyala(kaynak: Path | str, hedef: Path | str, *,
            dosya: Path | str | None = None,
            gecmis: Path | str | None = None,
            simdi: float | None = None) -> dict[str, Any]:
    src = Path(dosya) if dosya is not None else son_yedek(kaynak)
    if src is None or not src.is_file():
        return {"ok": False, "reason": "kaynak yedek dosyası yok"}
    h = Path(hedef)
    try:
        h.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": False, "reason": f"hedef oluşturulamadı: {type(exc).__name__}"}
    dst = h / src.name
    onceki: Path | None = None
    if dst.exists():
        onceki = dst.with_suffix(dst.suffix + ".eski")
        try:
            os.replace(dst, onceki)
        except OSError as exc:
            return {"ok": False, "reason": f"eski kopya alınamadı: {type(exc).__name__}"}
    try:
        shutil.copy2(src, dst)
    except OSError as exc:
        return {"ok": False, "reason": f"kopyalama hatası: {type(exc).__name__}"}
    a, b = sha256(src), sha256(dst)
    an = time.time() if simdi is None else float(simdi)
    try:
        ayni_disk = (src.drive.lower() == dst.drive.lower()
                     if src.drive and dst.drive else None)
    except Exception:
        ayni_disk = None
    row = {"ts": an, "at": time.strftime("%Y-%m-%d %H:%M:%S",
                                        time.localtime(an)),
           "dosya": src.name, "boyut": dst.stat().st_size,
           "sha256_kaynak": a, "sha256_hedef": b, "eslesti": a == b,
           "hedef": str(dst), "onceki": str(onceki) if onceki else None,
           "ayni_disk": ayni_disk}
    _gecmis_yaz(gecmis if gecmis is not None else GECMIS, row)
    if a != b:
        return {"ok": False, "reason": "SHA uyuşmadı", "kayit": row}
    return {"ok": True, **row,
            "uyari": ("kaynak ve hedef aynı diskte" if ayni_disk else "")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Yedeği ikinci diske kopyala")
    ap.add_argument("kaynak")
    ap.add_argument("hedef")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = kopyala(a.kaynak, a.hedef)
    print(json.dumps(r, ensure_ascii=False, indent=None if a.json else 2))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
