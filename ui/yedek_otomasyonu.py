"""Günlük şifreli yedek otomasyonu + geri yükleme tatbikatı.

- Yedekler ``users/backups/otomatik`` altında tutulur; yalnız bu klasördeki
  ``backup_*`` dizinleri döndürülür (elle alınan yedeklere DOKUNULMAZ).
- Son 7 yedek saklanır (``TUT``).
- Sırlar (kasa dosyası dahil) yalnız ``HSC_BACKUP_PAROLA`` ortam değişkeni
  verilmişse şifreli zarfla yedeğe girer; parola diske YAZILMAZ.
- Zamanlama: mevcut ``ui.autonomous_scheduler`` günlük 00:00 bloğu çağırır
  (yeni süreç yok). ``python -m ui.yedek_otomasyonu`` elle/tek seferlik çalışır.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OTO_KOK = ROOT / "users" / "backups" / "otomatik"
TUT = 7
ARALIK_SN = 24 * 3600


def _yedekler(kok: Path | str) -> list[Path]:
    """En yeni önce; yalnız ``backup_*`` DİZİNLERİ."""
    return sorted((p for p in Path(kok).glob("backup_*") if p.is_dir()),
                  key=lambda p: p.name, reverse=True)


def son_yedek(kok: Path | str | None = None) -> Path | None:
    y = _yedekler(kok if kok is not None else OTO_KOK)
    return y[0] if y else None


def temizle(kok: Path | str | None = None, tut: int = TUT) -> list[str]:
    """En yeni ``tut`` yedeği bırak; fazlasını sil. Yalnız oto kokunda çalışır."""
    silinen: list[str] = []
    for p in _yedekler(kok if kok is not None else OTO_KOK)[max(0, int(tut)):]:
        shutil.rmtree(p, ignore_errors=True)
        silinen.append(p.name)
    return silinen


def gerekli_mi(kok: Path | str | None = None, aralik_sn: float = ARALIK_SN,
               simdi: float | None = None) -> bool:
    son = son_yedek(kok)
    if son is None:
        return True
    an = time.time() if simdi is None else float(simdi)
    try:
        yas = an - son.stat().st_mtime
    except OSError:
        return True
    return yas >= float(aralik_sn)


def gunluk_al(*, kok: Path | str | None = None, tut: int = TUT,
              user_dir: Path | str | None = None, password: str | None = None,
              simdi: float | None = None, zorla: bool = False) -> dict[str, Any]:
    """Gerekliyse (veya zorla) şifreli yedek al, sonra ``tut``a indir."""
    hedef = Path(kok) if kok is not None else OTO_KOK
    if not zorla and not gerekli_mi(hedef, simdi=simdi):
        return {"ok": True, "atlandi": "taze", "path": str(son_yedek(hedef)),
                "live_allowed": False}
    parola = password if password is not None else (
        os.environ.get("HSC_BACKUP_PAROLA") or None)
    from ui import backup_recovery as br

    r = br.create_backup(user_dir=Path(user_dir) if user_dir is not None else None,
                         root=hedef, password=parola)
    silinen = temizle(hedef, tut) if r.get("ok") else []
    return {**r, "silinen": silinen, "tut": int(tut),
            "sirlar_dahil": bool(parola and r.get("secrets_encrypted")),
            "konum": str(hedef)}


def kasa_uyarisi(kok: Path | str | None = None) -> str:
    """Son oto yedek kasayı içermiyorsa kısa Türkçe uyarı; sorun yoksa ''."""
    son = son_yedek(kok)
    if son is None:
        return "Henüz otomatik yedek yok."
    try:
        m = json.loads((son / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "Yedek manifesti okunamadı."
    if not (isinstance(m, dict) and m.get("secrets_encrypted")):
        return ("Kasa yedeğe girmiyor: HSC_BACKUP_PAROLA verilmedi "
                "(sırlar yedek dışı).")
    return ""


def dogrula_yedek(kok: Path | str | None = None) -> dict[str, Any]:
    """Son yedeğin hafif bütünlük kontrolü: manifest + zarf başlığı + hash."""
    from ui import backup_recovery as br

    son = son_yedek(kok)
    if son is None:
        return {"ok": False, "reason": "yedek:yok", "path": None}
    try:
        m = json.loads((son / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason": "manifest_bozuk", "path": str(son)}
    if not isinstance(m, dict):
        return {"ok": False, "reason": "manifest_bozuk", "path": str(son)}
    if m.get("secrets_encrypted"):
        zarf = son / br.SECRETS_ENVELOPE
        if not zarf.is_file():
            return {"ok": False, "reason": "zarf_yok", "path": str(son)}
        try:
            ham = zarf.read_bytes()
            bas = br.bc.baslik_oku(ham)
        except Exception:  # noqa: BLE001
            return {"ok": False, "reason": "zarf_basligi_bozuk", "path": str(son)}
        if bas.get("magic") != br.bc.MAGIC:
            return {"ok": False, "reason": "zarf_magic_yanlis", "path": str(son)}
    v = br.verify_backup(son)
    ok = bool(v.get("ok") and v.get("valid"))
    return {"ok": ok, "reason": "ok" if ok else "hash_uyusmuyor",
            "valid": v.get("valid"), "files": v.get("files"),
            "path": str(son)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Günlük şifreli yedek")
    ap.add_argument("--zorla", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tatbikat", metavar="HEDEF",
                    help="son yedeği HEDEF klasöre geri yükle ve doğrula")
    args = ap.parse_args(argv)
    if args.tatbikat:
        from ui import backup_recovery as br

        son = son_yedek()
        if son is None:
            print(json.dumps({"ok": False, "reason": "yedek:yok"}, ensure_ascii=False))
            return 1
        parola = os.environ.get("HSC_BACKUP_PAROLA") or None
        r = br.restore_test(son, Path(args.tatbikat), password=parola)
    else:
        r = gunluk_al(zorla=args.zorla)
    print(json.dumps(r, ensure_ascii=False, default=str))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
