"""P0-74 — TOTP (RFC 6238) iki adımlı doğrulama, VARSAYILAN KAPALI.

- `pyotp` kurulu değil: HOTP/TOTP burada RFC 4226/6238'e göre uygulanır ve
  RFC test vektörleriyle doğrulanır (tests/test_p0_74_2fa.py).
- Sır DÜZ METİN saklanmaz: `users/totp_2fa.json` içinde yalnız
  `ui.backup_crypto` zarfı (AES-256-GCM + scrypt) tutulur. Zarf anahtarı
  `users/totp_master.key` dosyasındadır (0600, değeri asla loglanmaz).
- Kurtarma kodları bir kez düz gösterilir; dosyada yalnız SHA-256 özeti
  kalır ve her kod tek kullanımlıktır.
- 2FA kapalıyken `dogrula` her zaman ok döner: eski giriş aynen çalışır.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from ui import backup_crypto

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "totp_2fa.json"
KEY_FILE = ROOT / "users" / "totp_master.key"
#: P0-74 açığı: 2FA denemeleri PAROLA sayacından AYRI tutulur
#: (`ui/giris_kilidi.py` yalnız parola içindir; bu modül onu import ETMEZ).
SAYAC = ROOT / "users" / "totp_sayaci.json"

PERIYOT = 30
HANE = 6
PENCERE = 1
BAGLAM = "totp_2fa"
KURTARMA_ADET = 8
MAX_DENEME = 5
KILIT_SN = 300.0


# ---------------------------------------------------------------- TOTP/HOTP
def hotp(sir: bytes, sayac: int, hane: int = HANE) -> str:
    """RFC 4226 HOTP: HMAC-SHA1 + dinamik kesme."""
    ozet = hmac.new(sir, struct.pack(">Q", int(sayac)), hashlib.sha1).digest()
    ofset = ozet[-1] & 0x0F
    kod = (struct.unpack(">I", ozet[ofset:ofset + 4])[0] & 0x7FFFFFFF
           ) % (10 ** int(hane))
    return str(kod).zfill(int(hane))


def totp(sir: bytes, at: float | None = None, periyot: int = PERIYOT,
         hane: int = HANE) -> str:
    """RFC 6238 TOTP: zaman / periyot sayacı."""
    an = time.time() if at is None else float(at)
    return hotp(sir, int(an) // int(periyot), hane)


def eslesen_adim(sir: bytes, kod: str, at: float | None = None,
                 pencere: int = PENCERE, periyot: int = PERIYOT,
                 hane: int = HANE) -> int | None:
    """Kodun eşleştiği 30 sn'lik zaman adımı; yoksa None."""
    temiz = re.sub(r"\s+", "", str(kod or ""))
    if not temiz.isdigit() or len(temiz) != int(hane):
        return None
    an = time.time() if at is None else float(at)
    adim = int(an) // int(periyot)
    for i in range(-int(pencere), int(pencere) + 1):
        if hmac.compare_digest(totp(sir, (adim + i) * periyot, periyot, hane),
                               temiz):
            return adim + i
    return None


def dogrula_kod(sir: bytes, kod: str, at: float | None = None,
                pencere: int = PENCERE, periyot: int = PERIYOT,
                hane: int = HANE) -> bool:
    """±pencere adım toleransı, sabit zamanlı karşılaştırma."""
    return eslesen_adim(sir, kod, at, pencere, periyot, hane) is not None


def yeni_sir() -> str:
    """20 bayt rastgelelik → base32 (boşluksuz, büyük harf)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def sir_bayt(sir: str) -> bytes:
    metin = re.sub(r"\s+", "", str(sir or "")).upper()
    metin += "=" * ((8 - len(metin) % 8) % 8)
    return base64.b32decode(metin, casefold=True)


def otpauth_uri(user: str, sir: str, issuer: str = "HSC Borsa") -> str:
    return ("otpauth://totp/" + quote(f"{issuer}:{user}") +
            f"?secret={sir}&issuer={quote(issuer)}&digits={HANE}"
            f"&period={PERIYOT}&algorithm=SHA1")


# ---------------------------------------------------------------- depolama
def _anahtar() -> str:
    """Makine anahtarı (0600). Değeri döndürülür ama ASLA loglanmaz."""
    try:
        mevcut = KEY_FILE.read_text(encoding="utf-8").strip()
        if mevcut:
            return mevcut
    except OSError:
        pass
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    yeni = secrets.token_hex(32)
    try:
        fd = os.open(str(KEY_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return KEY_FILE.read_text(encoding="utf-8").strip()
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(yeni)
    return yeni


def _sirle(metin: str) -> str:
    return backup_crypto.zarf_olustur(
        str(metin).encode("utf-8"), _anahtar(), baglam=BAGLAM).decode("ascii")


def _coz(zarf: str) -> str:
    return backup_crypto.zarf_ac(zarf, _anahtar(), baglam=BAGLAM).decode("utf-8")


def _kayit() -> dict[str, Any]:
    try:
        veri = json.loads(STATE.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def _dar_izin(p: Path) -> None:
    try:
        from ui import dosya_izni

        dosya_izni.sikilastir(p)
    except Exception:
        pass


def _yaz(veri: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    gecici = STATE.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    os.replace(gecici, STATE)
    _dar_izin(STATE)


def _kullanici(user: str) -> str:
    return str(user or "").strip().lower()


def _kurtarma_ozet(user: str, kod: str) -> str:
    temiz = re.sub(r"[^A-Z0-9]", "", str(kod or "").upper())
    return hashlib.sha256(f"totp:{user}:{temiz}".encode("utf-8")).hexdigest()


def _kurtarma_uret() -> list[str]:
    # Karışmayan alfabe (0/O, 1/I/L yok), 8 karakter, 4-4 gösterim.
    alfabe = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    kodlar = []
    for _ in range(KURTARMA_ADET):
        ham = "".join(secrets.choice(alfabe) for _ in range(8))
        kodlar.append(f"{ham[:4]}-{ham[4:]}")
    return kodlar


# ---------------------------------------------------------------- 2FA sayacı
def _sayac_oku() -> dict[str, Any]:
    try:
        veri = json.loads(SAYAC.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def _sayac_yaz(veri: dict[str, Any]) -> None:
    SAYAC.parent.mkdir(parents=True, exist_ok=True)
    gecici = SAYAC.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    os.replace(gecici, SAYAC)
    _dar_izin(SAYAC)


def _kilit_durumu(user: str, simdi: float | None = None) -> tuple[bool, float]:
    rec = _sayac_oku().get(user) or {}
    an = time.time() if simdi is None else float(simdi)
    kalan = float(rec.get("locked_until") or 0.0) - an
    return (kalan > 0, round(max(kalan, 0.0), 1))


def _deneme_basarisiz(user: str, simdi: float | None = None) -> dict[str, Any]:
    veri = _sayac_oku()
    rec = veri.get(user) or {}
    fails = int(rec.get("fails") or 0) + 1
    an = time.time() if simdi is None else float(simdi)
    yeni: dict[str, Any] = {"fails": fails, "son": an}
    if fails >= MAX_DENEME:
        yeni = {"fails": 0, "son": an, "locked_until": an + KILIT_SN}
    veri[user] = yeni
    _sayac_yaz(veri)
    return yeni


def _deneme_sifirla(user: str) -> None:
    veri = _sayac_oku()
    if user in veri:
        veri.pop(user, None)
        _sayac_yaz(veri)


def durum(user: str) -> dict[str, Any]:
    rec = _kayit().get(_kullanici(user)) or {}
    return {"aktif": bool(rec.get("aktif")),
            "kurtarma_kalan": len(rec.get("kurtarma") or []),
            "bekleyen": bool(rec.get("bekleyen_sir"))}


def baslat(user: str) -> dict[str, Any]:
    """Yeni sır üret ve DOĞRULANANA kadar 'bekleyen' olarak sakla."""
    ad = _kullanici(user)
    if not ad:
        return {"ok": False, "reason": "kullanici_yok"}
    sir = yeni_sir()
    kayit = _kayit()
    rec = kayit.get(ad) or {}
    rec["bekleyen_sir"] = _sirle(sir)
    rec["bekleyen_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    kayit[ad] = rec
    _yaz(kayit)
    return {"ok": True, "sir": sir, "uri": otpauth_uri(ad, sir)}


def etkinlestir(user: str, kod: str, at: float | None = None) -> dict[str, Any]:
    """Authenticator'dan gelen kodla kurulumu doğrula; kurtarma kodlarını bir kez döndür."""
    ad = _kullanici(user)
    kayit = _kayit()
    rec = kayit.get(ad) or {}
    if not rec.get("bekleyen_sir"):
        return {"ok": False, "reason": "kurulum_baslatilmadi"}
    try:
        sir = _coz(str(rec["bekleyen_sir"]))
    except Exception:
        return {"ok": False, "reason": "sir_cozulemedi"}
    if not dogrula_kod(sir_bayt(sir), kod, at=at):
        return {"ok": False, "reason": "kod_gecersiz"}
    kodlar = _kurtarma_uret()
    rec["sir"] = rec.pop("bekleyen_sir")
    rec.pop("bekleyen_at", None)
    rec["aktif"] = True
    rec["kurtarma"] = [_kurtarma_ozet(ad, k) for k in kodlar]
    rec["etkin_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    kayit[ad] = rec
    _yaz(kayit)
    return {"ok": True, "kurtarma": kodlar}


def dogrula(user: str, kod: str, at: float | None = None) -> dict[str, Any]:
    """Giriş kontrolü. 2FA kapalıysa HER ZAMAN ok (eski davranış korunur)."""
    ad = _kullanici(user)
    kayit = _kayit()
    rec = kayit.get(ad) or {}
    if not rec.get("aktif"):
        return {"ok": True, "iki_adim": False, "kurtarma": False,
                "reason": "kapali"}
    kilit, kalan_sn = _kilit_durumu(ad)
    if kilit:
        return {"ok": False, "iki_adim": True, "kurtarma": False,
                "reason": "cok_fazla_deneme", "kalan_sn": kalan_sn}
    temiz = re.sub(r"\s+", "", str(kod or ""))
    if temiz.isdigit():
        try:
            adim = eslesen_adim(sir_bayt(_coz(str(rec.get("sir")))), temiz, at=at)
        except Exception:
            adim = None
        if adim is not None:
            try:
                son = int(rec.get("son_adim") or -1)
            except (TypeError, ValueError):
                son = -1
            if adim <= son:
                # P0-74 açığı: aynı (veya eski) 30 sn'lik adım ikinci kez kabul
                # edilmez. Kayıt: son_adim (sır değil).
                return {"ok": False, "iki_adim": True, "kurtarma": False,
                        "reason": "kod_tekrar", "adim": adim, "son_adim": son}
            rec["son_adim"] = adim
            kayit[ad] = rec
            try:
                _yaz(kayit)
            except OSError:
                pass  # kalıcı değilse bir sonraki girişte tekrar korunmaya çalışılır
            _deneme_sifirla(ad)
            return {"ok": True, "iki_adim": True, "kurtarma": False,
                    "reason": "totp", "adim": adim}
    ozet = _kurtarma_ozet(ad, kod)
    ozetler = [str(x) for x in (rec.get("kurtarma") or [])]
    for i, x in enumerate(ozetler):
        if hmac.compare_digest(x, ozet):
            ozetler.pop(i)
            rec["kurtarma"] = ozetler
            kayit[ad] = rec
            _yaz(kayit)
            _deneme_sifirla(ad)
            return {"ok": True, "iki_adim": True, "kurtarma": True,
                    "kalan_kurtarma": len(ozetler), "reason": "kurtarma"}
    _deneme_basarisiz(ad)
    kilit, kalan_sn = _kilit_durumu(ad)
    return {"ok": False, "iki_adim": True, "kurtarma": False,
            "reason": "cok_fazla_deneme" if kilit else "kod_gecersiz",
            "kalan_sn": kalan_sn,
            "kalan_deneme": 0 if kilit else max(
                0, MAX_DENEME - int((_sayac_oku().get(ad) or {}).get("fails") or 0))}


def kapat(user: str, kod: str, at: float | None = None) -> dict[str, Any]:
    """Geçerli TOTP/kurtarma koduyla 2FA'yı kapat (tek adım, açık onay)."""
    ad = _kullanici(user)
    kayit = _kayit()
    rec = kayit.get(ad) or {}
    if not rec.get("aktif"):
        return {"ok": True, "reason": "zaten_kapali"}
    sonuc = dogrula(ad, kod, at=at)
    if not sonuc.get("ok"):
        return {"ok": False, "reason": "kod_gecersiz"}
    kayit = _kayit()
    kayit.pop(ad, None)
    _yaz(kayit)
    return {"ok": True, "reason": "kapatildi"}
