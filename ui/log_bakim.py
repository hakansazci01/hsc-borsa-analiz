"""Günlük bakım: log döndürme, disk uyarısı, sağlık dry-run.

- Loglar boyut sınırını aşınca ``.1.gz`` (en yeni) … ``.N.gz`` olarak döndürülür;
  en fazla ``TUT`` arşiv saklanır. Aktif dosya SİLİNMEZ, yeni dosyaya geçilir.
- Disk boş alanı eşiğin altındaysa anlaşılır Türkçe uyarı döner.
- Sağlık kontrolü port dinlemeye bakar; ``dry_run=False`` iken eksik süreç
  yalnız MEVCUT ``launch_all.py`` ile yeniden başlatılır. Testler/canlı asla
  dry_run dışında çağırmaz.
"""
from __future__ import annotations

import gzip
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MAX_BAYT = 10 * 1024 * 1024
TUT = 5
DISK_ESIK_ORAN = 0.10
DISK_ESIK_BAYT = 500 * 1024 * 1024
PORTLAR = {"backend": 8010, "panel": 8501}


def _boyut(p: Path) -> int:
    try:
        return p.stat().st_size if p.exists() else 0
    except OSError:
        return 0


def dondur(yol: Path | str, *, max_bayt: int = MAX_BAYT,
           tut: int = TUT) -> dict[str, Any]:
    """Boyut sınırını aşan logu ``.1.gz``e taşı; eski arşivleri kaydır."""
    p = Path(yol)
    boyut = _boyut(p)
    if boyut <= int(max_bayt):
        return {"ok": True, "donduruldu": False, "boyut": boyut}
    try:
        for i in range(int(tut) - 1, 0, -1):
            kaynak = p.with_name(p.name + f".{i}.gz")
            hedef = p.with_name(p.name + f".{i + 1}.gz")
            if kaynak.exists():
                os.replace(kaynak, hedef)
        ham = p.with_name(p.name + ".1")
        os.replace(p, ham)
        with ham.open("rb") as f, gzip.open(str(ham) + ".gz", "wb") as g:
            shutil.copyfileobj(f, g)
        ham.unlink()
        for arsiv in p.parent.glob(p.name + ".*.gz"):
            try:
                n = int(arsiv.name.rsplit(".", 2)[-2])
            except (ValueError, IndexError):
                continue
            if n > int(tut):
                arsiv.unlink(missing_ok=True)
        return {"ok": True, "donduruldu": True, "boyut": boyut,
                "arsiv": str(p) + ".1.gz"}
    except OSError as exc:
        return {"ok": False, "donduruldu": False,
                "reason": f"{type(exc).__name__}: {exc}"}


def disk_uyarisi(yol: Path | str | None = None, *,
                 esik_oran: float = DISK_ESIK_ORAN,
                 esik_bayt: int = DISK_ESIK_BAYT) -> dict[str, Any]:
    p = Path(yol) if yol is not None else ROOT
    try:
        k = shutil.disk_usage(p)
    except OSError as exc:
        return {"uyari": True, "mesaj": f"Disk alanı okunamadı: {type(exc).__name__}",
                "bos_bayt": None, "oran": None}
    oran = (k.free / k.total) if k.total else 0.0
    dolu = oran < float(esik_oran) or k.free < int(esik_bayt)
    return {"uyari": bool(dolu), "bos_bayt": int(k.free), "oran": round(oran, 4),
            "mesaj": (f"Disk alanı az: {k.free / 1e9:.1f} GB boş "
                      f"(%{oran * 100:.1f}). Eski log/yedekleri temizleyin."
                      if dolu else "")}


def port_dinliyor(port: int, host: str = "127.0.0.1",
                  timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def saglik(*, dry_run: bool = True, portlar: dict[str, int] | None = None,
           port_fn: Any = None) -> dict[str, Any]:
    """Port durumu; eksikse yalnız dry_run=False iken launch_all.py çağrılır."""
    p = portlar or PORTLAR
    dene = port_fn or port_dinliyor
    durum = {ad: bool(dene(port)) for ad, port in p.items()}
    eksik = [ad for ad, ok in durum.items() if not ok]
    eylem: list[dict[str, Any]] = []
    if eksik and not dry_run:
        try:
            r = subprocess.run([sys.executable, str(ROOT / "launch_all.py")],
                               cwd=str(ROOT), capture_output=True, text=True,
                               timeout=180)
            eylem.append({"komut": "launch_all.py", "kod": r.returncode})
        except Exception as exc:  # noqa: BLE001
            eylem.append({"komut": "launch_all.py",
                          "hata": type(exc).__name__})
    return {"ok": not eksik, "portlar": durum, "eksik": eksik,
            "dry_run": bool(dry_run), "eylem": eylem}


def bakim(dizin: Path | str | None = None,
          dosyalar: tuple[str, ...] | None = None,
          *, max_bayt: int = MAX_BAYT, tut: int = TUT) -> dict[str, Any]:
    """Belirtilen logları döndür + disk uyarısı (varsayılan users/)."""
    base = Path(dizin) if dizin is not None else (ROOT / "users")
    adlar = dosyalar or ("autostart.log", "backend.log", "launch_app.log",
                        "kill_switch.log")
    sonuc = [{"dosya": ad, **dondur(base / ad, max_bayt=max_bayt, tut=tut)}
             for ad in adlar]
    return {"ok": all(x["ok"] for x in sonuc), "dosyalar": sonuc,
            "disk": disk_uyarisi(base)}


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Günlük bakım (log döndürme)")
    ap.add_argument("--dizin", default=None)
    ap.add_argument("--saglik", action="store_true")
    ap.add_argument("--dry-run", action="store_true", default=True)
    a = ap.parse_args(argv)
    r = saglik(dry_run=True) if a.saglik else bakim(a.dizin)
    print(json.dumps(r, ensure_ascii=False, default=str))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
