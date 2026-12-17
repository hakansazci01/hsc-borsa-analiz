"""Sır dosyası izinlerini sıkılaştırma + ana anahtar konumu uyarısı.

POSIX'te sır dosyaları 0600 olur. Windows'ta chmod işe yaramaz; bunun yerine
icacls ile kalıtım kaldırılır ve yalnız geçerli kullanıcı + SYSTEM kalır
(ACL sıkılaştırma). Dosya İÇERİĞİ okunmaz/yazılmaz.
"""
from __future__ import annotations

import getpass
import os
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MOD = 0o600

#: Dar izinle tutulması gereken sır dosyaları (repo köküne göre).
SIR_DOSYALAR = (
    "users/accounts_vault.json.enc",
    "users/totp_2fa.json",
    "users/totp_master.key",
    "users/totp_sayaci.json",
    "users/mobil_onay_denetim.jsonl",
)

ONEDRIVE_UYARI = ("Ana anahtar kasa ile aynı yedek klasöründe. "
                  "Ayrı bir yere taşımayı düşünün.")


def _kullanici() -> str:
    return (getpass.getuser() or os.environ.get("USERNAME") or "").strip()


def _acl_satirlari(p: Path) -> list[str]:
    """icacls çıktısındaki asıl (principal:izin) satırlarını döndür."""
    r = subprocess.run(["icacls", str(p)], capture_output=True, text=True,
                       errors="replace", timeout=20)
    if r.returncode != 0:
        return []
    satirlar = []
    for ln in (r.stdout or "").splitlines():
        s = ln.strip()
        if ":" in s and "(" in s and not s.lower().startswith("successfully"):
            satirlar.append(s)
    return satirlar


def izin_dar_mi(path: Path | str) -> bool:
    """Dosya izni dar mı? POSIX: grup/diğer biti yok (0600 veya daha dar).
    Windows: kalıtım yok ve yalnız geçerli kullanıcı + SYSTEM var."""
    p = Path(path)
    if not p.exists():
        return False
    if os.name == "nt":
        satirlar = _acl_satirlari(p)
        if not satirlar:
            return False
        user = _kullanici().lower()
        kullanici_var = False
        for s in satirlar:
            if "(i)" in s.lower():
                return False
            low = s.lower()
            if user and user in low:
                kullanici_var = True
            elif "system" in low:
                pass
            else:
                return False
        return kullanici_var
    try:
        return (p.stat().st_mode & 0o077) == 0
    except OSError:
        return False


def sikilastir(path: Path | str, mode: int = MOD) -> dict[str, Any]:
    """Tek dosyayı daralt. POSIX: chmod 0600. Windows: icacls ACL (kalıtım kaldır,
    yalnız kullanıcı + SYSTEM)."""
    p = Path(path)
    try:
        if not p.exists():
            return {"ok": True, "yok": True, "path": str(p)}
        if os.name == "nt":
            user = _kullanici()
            if not user:
                return {"ok": False, "path": str(p), "reason": "kullanici_bilinmiyor"}
            r = subprocess.run(
                ["icacls", str(p), "/inheritance:r", "/grant:r",
                 f"{user}:F", "*S-1-5-18:F"],
                capture_output=True, text=True, errors="replace", timeout=20)
            if r.returncode != 0:
                return {"ok": False, "path": str(p),
                        "reason": (r.stderr or r.stdout or "icacls hata").strip()[:200]}
            if not izin_dar_mi(p):
                return {"ok": False, "path": str(p), "reason": "acl_dogrulanamadi"}
            return {"ok": True, "yontem": "acl", "kullanici": user, "path": str(p)}
        os.chmod(p, mode)
        return {"ok": True, "mode": oct(p.stat().st_mode & 0o777),
                "path": str(p)}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "path": str(p),
                "reason": f"{type(exc).__name__}: {exc}"}


def mevcut_sirlari_sikilastir(kok: Path | str | None = None) -> list[dict[str, Any]]:
    """Bir kerelik: mevcut sır dosyalarının izinlerini daralt (içerik okunmaz)."""
    base = Path(kok) if kok is not None else ROOT
    return [sikilastir(base / ad) for ad in SIR_DOSYALAR]


def onedrive_uyarisi(yol: Path | str | None = None) -> str:
    """Ana anahtar OneDrive içindeyse uyarı metni; değilse boş.

    Taşıma YAPMAZ — yalnız uyarır (Hakan'ın kararı).
    """
    p = Path(yol) if yol is not None else (ROOT / "keys" / "admin_master.key")
    try:
        var = p.exists()
    except OSError:
        var = False
    return ONEDRIVE_UYARI if var and "onedrive" in str(p).lower() else ""
