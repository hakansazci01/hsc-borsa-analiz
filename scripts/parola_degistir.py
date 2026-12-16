"""Kasa dosyası parolasını değiştir + yeniden şifrele (fail-closed).

Akış: eski parolayla aç → yeni parolayla yeniden şifrele → geçici dosyaya yaz →
yeni parolayla GERİ OKU ve içerik aynı mı doğrula → ancak başarılıysa yerine koy.
Eski dosya ``.eski`` uzantısıyla saklanır. Parola asla log'a/çıktıya yazılmaz.

Kullanım (parola komut satırına YAZILMAZ, echo edilmeden sorulur):
    python scripts/parola_degistir.py --kasa users/accounts_vault.json.enc
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ui import backup_crypto as bc  # noqa: E402

BAGLAM = "accounts_vault"


def degistir(yol: Path | str, eski: str, yeni: str, yeni_tekrar: str, *,
             baglam: str = BAGLAM) -> dict:
    """Kasa dosyasını yeniden şifrele. Parolalar dönüş değerine YAZILMAZ."""
    if not yeni or yeni != yeni_tekrar:
        return {"ok": False, "reason": "yeni_parolalar_uyusmuyor"}
    p = Path(yol)
    if not p.is_file():
        return {"ok": False, "reason": "kasa_dosyasi_yok"}
    try:
        duz = bc.zarf_ac(p.read_bytes(), eski, baglam=baglam)
    except bc.SifreHatasi:
        return {"ok": False, "reason": "eski_parola_yanlis"}
    except bc.ZarfHatasi as exc:
        return {"ok": False, "reason": f"zarf:{exc.kod}"}
    yeni_zarf = bc.zarf_olustur(duz, yeni, baglam=baglam)
    try:
        geri = bc.zarf_ac(yeni_zarf, yeni, baglam=baglam)
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "dogrulama_basarisiz"}
    if geri != duz:
        return {"ok": False, "reason": "dogrulama_basarisiz"}
    yedek = p.with_suffix(p.suffix + ".eski")
    tmp = None
    try:
        shutil.copy2(p, yedek)
        fd, tmp = tempfile.mkstemp(prefix=p.name + ".", dir=str(p.parent))
        with os.fdopen(fd, "wb") as fh:
            fh.write(yeni_zarf)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except OSError as exc:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return {"ok": False, "reason": f"yazma_hatasi:{type(exc).__name__}"}
    return {"ok": True, "yol": str(p), "yedek": str(yedek),
            "dogrulandi": True}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Kasa parolasını değiştir")
    ap.add_argument("--kasa", default=str(ROOT / "users" / "accounts_vault.json.enc"))
    a = ap.parse_args(argv)
    eski = getpass.getpass("Eski parola: ")
    yeni = getpass.getpass("Yeni parola: ")
    tekrar = getpass.getpass("Yeni parola (tekrar): ")
    r = degistir(a.kasa, eski, yeni, tekrar)
    print("TAMAM: kasa yeniden şifrelendi, .eski yedeği alındı."
          if r.get("ok") else f"RED: {r.get('reason')}")
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
