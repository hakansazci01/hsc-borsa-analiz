"""A.2b — Mevcut yedek arşivini yeni parolayla yeniden paketle.

Kaynak `backup_*` klasörü olduğu gibi korunur. Dosyalar yeni `backup_<zaman>`
klasörüne kopyalanır; `secrets.enc` zarfı eski yedek parolasıyla açılıp YENİ
parolayla yeniden şifrelenir ve yeni parolayla geri okunarak doğrulanır.
Parola çıktıya/log'a yazılmaz. Hata halinde yarım hedef bırakılmaz."""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import backup_crypto as bc  # noqa: E402
from ui import backup_recovery as br  # noqa: E402


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for parca in iter(lambda: fh.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def _yeni_ad(kok: Path) -> Path:
    taban = f"backup_{time.strftime('%Y%m%d_%H%M%S')}"
    aday = kok / taban
    n = 1
    while aday.exists():
        aday = kok / f"{taban}_{n}"
        n += 1
    return aday


def _gecmis_yaz(yol: Path, row: dict[str, Any]) -> None:
    try:
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass


def yeniden_paketle(kaynak: Path | str, *, eski_parola: str | None = None,
                    yeni_parola: str | None = None,
                    hedef_kok: Path | str | None = None,
                    gecmis: Path | str | None = None) -> dict[str, Any]:
    src = Path(kaynak)
    if not src.is_dir():
        return {"ok": False, "reason": "kaynak_yedek_yok"}
    manifest_yolu = src / br.MANIFEST
    try:
        manifest = json.loads(manifest_yolu.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("manifest")
    except (OSError, ValueError):
        return {"ok": False, "reason": "manifest_okunamadi"}
    zarf_yolu = src / br.SECRETS_ENVELOPE
    yeni_zarf: bytes | None = None
    sir_adlari: list[str] = []
    if zarf_yolu.is_file():
        if not eski_parola or not yeni_parola:
            return {"ok": False, "reason": "parola_yok"}
        try:
            duz = bc.zarf_ac(zarf_yolu.read_bytes(), eski_parola, baglam=src.name)
        except bc.SifreHatasi:
            return {"ok": False, "reason": "eski_parola_yanlis"}
        except bc.ZarfHatasi as exc:
            return {"ok": False, "reason": f"zarf:{exc.kod}"}
        try:
            paket = json.loads(duz.decode("utf-8")).get("files", {})
            sir_adlari = sorted(str(k) for k in paket)
        except Exception:  # noqa: BLE001
            return {"ok": False, "reason": "sifreli_metin_bozuk"}
    elif yeni_parola is None:
        yeni_parola = eski_parola or ""

    kok = Path(hedef_kok) if hedef_kok is not None else src.parent
    try:
        kok.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"ok": False, "reason": f"hedef_olusturulamadi:{type(exc).__name__}"}
    dest = _yeni_ad(kok)

    # Yeni zarf önce bellekte üretilip geri okunarak doğrulanır.
    if zarf_yolu.is_file():
        assert yeni_parola
        yeni_zarf = bc.zarf_olustur(duz, yeni_parola, baglam=dest.name)
        try:
            geri = bc.zarf_ac(yeni_zarf, yeni_parola, baglam=dest.name)
        except Exception:  # noqa: BLE001
            return {"ok": False, "reason": "dogrulama_basarisiz"}
        if geri != duz:
            return {"ok": False, "reason": "dogrulama_basarisiz"}

    entries: list[dict[str, Any]] = []
    try:
        dest.mkdir(parents=False, exist_ok=False)
        for eski in sorted(src.iterdir()):
            if not eski.is_file() or eski.name in (br.MANIFEST, br.SECRETS_ENVELOPE):
                continue
            hedef = dest / eski.name
            shutil.copy2(eski, hedef)
            entries.append({"name": eski.name, "sha256": _sha(hedef),
                            "size": hedef.stat().st_size})
        if yeni_zarf is not None:
            fd, tmp = tempfile.mkstemp(prefix=br.SECRETS_ENVELOPE + ".", dir=str(dest))
            with os.fdopen(fd, "wb") as fh:
                fh.write(yeni_zarf)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, dest / br.SECRETS_ENVELOPE)
            entries.append({"name": br.SECRETS_ENVELOPE,
                            "sha256": _sha(dest / br.SECRETS_ENVELOPE),
                            "size": (dest / br.SECRETS_ENVELOPE).stat().st_size,
                            "encrypted": True, "secret_files": sir_adlari})
        yeni_manifest = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
            "source": str(src), "files": entries, "live_allowed": False,
            "secrets_encrypted": yeni_zarf is not None,
            "secrets_reason": "" if yeni_zarf is not None else manifest.get("secrets_reason", ""),
            "secret_files": sir_adlari, "crypto": bc.parametreler(),
            "repacked_from": src.name,
        }
        br._atomik_yaz(dest / br.MANIFEST,
                       json.dumps(yeni_manifest, ensure_ascii=False, indent=2).encode("utf-8"),
                       mode=0o600)
    except OSError as exc:
        shutil.rmtree(dest, ignore_errors=True)
        return {"ok": False, "reason": f"yazma_hatasi:{type(exc).__name__}"}
    row = {"ts": time.time(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "kaynak": str(src), "hedef": str(dest), "dosya_sayisi": len(entries),
           "sir_yeniden_siflendi": yeni_zarf is not None}
    _gecmis_yaz(Path(gecmis) if gecmis is not None else ROOT / "users" / "yedek_yeniden_paket_gecmisi.jsonl", row)
    return {"ok": True, "hedef": str(dest), "dosya_sayisi": len(entries),
            "sir_yeniden_siflendi": yeni_zarf is not None, "dogrulandi": True}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Yedek arşivini yeni parolayla yeniden paketle")
    ap.add_argument("kaynak")
    ap.add_argument("--hedef-kok", default=None)
    a = ap.parse_args(argv)
    eski = getpass.getpass("Yedek eski parola (boş = sır zarfı yok): ") or None
    yeni = getpass.getpass("Yeni yedek parola: ")
    tekrar = getpass.getpass("Yeni yedek parola (tekrar): ")
    if yeni != tekrar:
        print("RED: yeni parolalar uyuşmuyor")
        return 1
    r = yeniden_paketle(a.kaynak, eski_parola=eski, yeni_parola=yeni or None,
                        hedef_kok=a.hedef_kok)
    print("TAMAM: yedek yeniden paketlendi, yeni zarf doğrulandı." if r.get("ok")
          else f"RED: {r.get('reason')}")
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
