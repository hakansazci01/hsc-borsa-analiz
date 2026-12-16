"""P0-68 — API ANAHTARI ŞİFRELİ KASASI.

Anahtarlar ``users/accounts_vault.json.enc`` içinde tek dosyada, düz metin
olarak DEĞİL, ``ui.backup_crypto`` zarfıyla (AES-256-GCM + scrypt) saklanır.
Anahtar kaynağı: ortam değişkeni ``HSC_VAULT_PAROLA`` (varsa) ya da yerel ana
anahtar ``keys/admin_master.key`` (``ui.sifre_kasasi._master()`` — DPAPI).
Parola dosyaya/loga/çıktıya yazılmaz.

Çözülemezse FAIL-CLOSED: ``({}, kod)`` döner, anahtar yok sayılır, uyarı verilir,
uydurma değer üretilmez.

Göç: ``goc_et`` eski düz metin ``.streamlit/secrets.toml`` içeriğini kasaya
taşır ve sonra düz metin alanları temizler. İkinci çalıştırmada değişiklik
yoktur (idempotent). Sır değerleri hiçbir dönüş alanında/logda yer almaz.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
USERS_DIR = ROOT / "users"
VAULT_PATH = USERS_DIR / "accounts_vault.json.enc"
LEGACY_SECRETS_PATH = ROOT / ".streamlit" / "secrets.toml"
BAGLAM = "accounts_vault"
ENV_PAROLA = "HSC_VAULT_PAROLA"
BOS_BASLIK = ("# P0-68: API anahtarları şifreli kasada "
              "(users/accounts_vault.json.enc).\n")

_LOG = logging.getLogger(__name__)


def _toml_yukle():
    try:
        import tomllib
    except ImportError:  # Python 3.10
        import tomli as tomllib
    return tomllib


def _parola(parola: str | None = None) -> str | None:
    """Kasayı açan parola: açık argüman → HSC_VAULT_PAROLA → yerel ana anahtar."""
    if parola is not None:
        return str(parola) if str(parola) else None
    env = os.getenv(ENV_PAROLA, "")
    if env:
        return env
    try:
        from ui import sifre_kasasi

        anahtar = sifre_kasasi._master()
        if anahtar:
            return anahtar.hex()
    except Exception:  # noqa: BLE001 — fail-closed
        return None
    return None


def _atomik_yaz(path: Path, veri: bytes, *, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(veri)
            fh.flush()
            os.fsync(fh.fileno())
        with contextlib.suppress(OSError):
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def kasa_var(path: Path | None = None) -> bool:
    return Path(path if path is not None else VAULT_PATH).is_file()


def kasa_yaz(veri: dict[str, Any], parola: str | None = None,
             path: Path | None = None) -> dict[str, Any]:
    """Şifreli kasayı atomik yaz. Değerler dönüşte/logda yer almaz."""
    from ui import backup_crypto as bc

    hedef = Path(path if path is not None else VAULT_PATH)
    p = _parola(parola)
    if not p:
        return {"ok": False, "reason": "kasa_parola_yok", "yazildi": False}
    if not isinstance(veri, dict):
        return {"ok": False, "reason": "kasa_veri_gecersiz", "yazildi": False}
    govde = json.dumps({"v": 1, "sections": veri}, sort_keys=True,
                       separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    try:
        zarf = bc.zarf_olustur(govde, p, baglam=BAGLAM)
        _atomik_yaz(hedef, zarf)
    except Exception as exc:  # noqa: BLE001 — fail-closed, düz yazma yok
        return {"ok": False, "reason": f"kasa_yazilamadi:{type(exc).__name__}",
                "yazildi": False}
    return {"ok": True, "yazildi": True, "path": str(hedef)}


def kasa_oku(parola: str | None = None,
             path: Path | None = None) -> tuple[dict[str, Any], str]:
    """Kasayı çöz → (bölümler, hata_kodu). Hata varsa ({}, kod); uydurma yok."""
    from ui import backup_crypto as bc

    hedef = Path(path if path is not None else VAULT_PATH)
    if not hedef.is_file():
        return {}, ""
    p = _parola(parola)
    if not p:
        _LOG.warning("şifreli anahtar kasası: parola yok — anahtarlar yok sayıldı")
        return {}, "kasa_parola_yok"
    try:
        duz = bc.zarf_ac(hedef.read_bytes(), p, baglam=BAGLAM)
    except bc.SifreHatasi as exc:
        _LOG.warning("şifreli anahtar kasası çözülemedi (%s) — anahtarlar yok sayıldı",
                     exc.kod)
        return {}, exc.kod
    except bc.ZarfHatasi as exc:
        _LOG.warning("şifreli anahtar kasası zarfı geçersiz (%s) — anahtarlar yok sayıldı",
                     exc.kod)
        return {}, exc.kod
    except Exception as exc:  # noqa: BLE001 — fail-closed
        _LOG.warning("şifreli anahtar kasası okunamadı (%s) — anahtarlar yok sayıldı",
                     type(exc).__name__)
        return {}, "kasa_okunamadi"
    try:
        govde = json.loads(duz.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}, "kasa_icerik_bozuk"
    bolumler = govde.get("sections") if isinstance(govde, dict) else None
    if not isinstance(bolumler, dict):
        return {}, "kasa_icerik_bozuk"
    out: dict[str, Any] = {}
    for sec, degerler in bolumler.items():
        if isinstance(degerler, dict):
            out[str(sec)] = {str(k): v for k, v in degerler.items()}
    return out, ""


def _duz_oku(path: Path | None = None) -> dict[str, Any]:
    sp = Path(path if path is not None else LEGACY_SECRETS_PATH)
    if not sp.is_file():
        return {}
    try:
        tomllib = _toml_yukle()
        data = tomllib.loads(sp.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — bozuk/okunamaz düz dosya = boş
        return {}
    return data if isinstance(data, dict) else {}


def duz_metin_var(path: Path | None = None) -> bool:
    """Düz metin secrets.toml içinde en az bir bölüm/anahtar var mı?"""
    veri = _duz_oku(path)
    return any(isinstance(v, dict) and v for v in veri.values()) or any(
        not isinstance(v, dict) for v in veri.values())


def _duz_temizle(path: Path | None = None) -> bool:
    """Düz metin alanları temizle: dosyada yalnız açıklama başlığı kalır."""
    sp = Path(path if path is not None else LEGACY_SECRETS_PATH)
    if not sp.is_file():
        return False
    _atomik_yaz(sp, BOS_BASLIK.encode("utf-8"), mode=0o600)
    return True


def goc_et(secrets_path: Path | None = None, vault_path: Path | None = None,
           parola: str | None = None) -> dict[str, Any]:
    """Düz metin secrets.toml → şifreli kasa; sonra düz metin alanları temizle.

    İdempotent: düz metin yoksa veya kasada aynı değerler varsa kasa dosyasına
    dokunulmaz. Değerler dönüş sözlüğünde YOKTUR (yalnız sayılar/durumlar).
    """
    sp = Path(secrets_path if secrets_path is not None else LEGACY_SECRETS_PATH)
    vp = Path(vault_path if vault_path is not None else VAULT_PATH)
    duz = _duz_oku(sp) if duz_metin_var(sp) else {}
    kasa, hata = kasa_oku(parola, vp)
    if hata:
        return {"ok": False, "reason": hata, "tasinan_bolum": 0,
                "tasinan_alan": 0, "degisiklik": False, "kasa": str(vp)}
    tasinan_bolum = 0
    tasinan_alan = 0
    degisti = False
    for sec, degerler in duz.items():
        if not isinstance(degerler, dict):
            continue
        hedef = kasa.setdefault(str(sec), {})
        if not isinstance(hedef, dict):
            hedef = {}
            kasa[str(sec)] = hedef
        tasinan_bolum += 1
        for anahtar, deger in degerler.items():
            if deger is None:
                continue
            metin = str(deger)
            if str(hedef.get(str(anahtar))) != metin:
                hedef[str(anahtar)] = metin
                tasinan_alan += 1
                degisti = True
    if degisti or (duz and not vp.is_file()):
        yaz = kasa_yaz(kasa, parola, vp)
        if not yaz.get("ok"):
            return {"ok": False, "reason": yaz.get("reason"),
                    "tasinan_bolum": 0, "tasinan_alan": 0,
                    "degisiklik": False, "kasa": str(vp)}
        degisti = True
    temizlendi = False
    if duz_metin_var(sp):
        temizlendi = _duz_temizle(sp)
        degisti = degisti or temizlendi
    return {"ok": True, "reason": "", "tasinan_bolum": tasinan_bolum,
            "tasinan_alan": tasinan_alan, "degisiklik": degisti,
            "duz_metin_temizlendi": temizlendi, "kasa": str(vp)}
