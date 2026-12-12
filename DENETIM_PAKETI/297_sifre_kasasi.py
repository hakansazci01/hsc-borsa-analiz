"""YÖNETİCİ ŞİFRE KASASI — yerel, doğrulanmış şifreli saklama.

Kullanıcı talebi: üst düzey yönetici girilen şifreleri görebilsin.
Mevcut hesaplar PBKDF2 tuzlu hash ile saklanır (geri kurtarılamaz); BU
KASA yalnızca YENİ kayıt/sıfırlama sonrası geçerlidir. Düz metin diske
YAZILMAZ: HMAC-SHA256 anahtar akışı + nonce + authentication tag.
Secret dışarı çıkmaz, emir/GO vermez, NO-GO korunur.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
# Anahtar veri dizininden (users/) AYRI tutulur: OS kullanıcı kasası (DPAPI)
# ile korunur; veri sızsa bile anahtar ayrı konumda/OS altında kalır.
KEY_DIR = ROOT / "keys"
MASTER_FILE = KEY_DIR / "admin_master.key"
# Geriye dönük uyum için takma adlar.
MASTER_KEY_FILE = MASTER_FILE
KEY_FILE = MASTER_FILE
KEY_STORE = MASTER_FILE
AUDIT_FILE = Path(auth.USERS_DIR) / "admin_kasa_denetim.jsonl"


def _dpapi_protect(data: bytes) -> bytes | None:
    """Windows DPAPI ile veriyi OS kullanıcı anahtarına bağla (None = kullanılamaz)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD),
                        ("pbData", ctypes.POINTER(ctypes.c_char))]

        buf = ctypes.create_string_buffer(data)
        inp = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        out = _BLOB()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out))
        if not ok:
            return None
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(out.pbData)
    except Exception:
        return None


def _dpapi_unprotect(data: bytes) -> bytes | None:
    """DPAPI ile korunmuş veriyi aç (başarısızsa None)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD),
                        ("pbData", ctypes.POINTER(ctypes.c_char))]

        buf = ctypes.create_string_buffer(data)
        inp = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        out = _BLOB()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out))
        if not ok:
            return None
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(out.pbData)
    except Exception:
        return None


def _master() -> bytes:
    try:
        if MASTER_FILE.exists():
            raw = MASTER_FILE.read_bytes()
            # OS kasasından (DPAPI) açmayı dene.
            un = _dpapi_unprotect(raw)
            if un is not None and len(un) >= 32:
                return un
            # Eski/ham anahtar (geriye dönük uyum).
            v = raw.strip()
            if len(v) >= 32:
                return v
        MASTER_FILE.parent.mkdir(parents=True, exist_ok=True)
        key = secrets.token_hex(32).encode("ascii")
        # OS kasasına bağla; kullanılamazsa ham (fail-open DEĞİL: anahtar yine üretilir).
        protected = _dpapi_protect(key)
        payload = protected if protected is not None else key
        fd, tmp = tempfile.mkstemp(prefix=MASTER_FILE.name + ".",
                                   dir=str(MASTER_FILE.parent))
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, MASTER_FILE)
        return key
    except OSError:
        return b""  # fail-closed


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out += hmac.new(key, nonce + counter.to_bytes(4, "big"),
                        hashlib.sha256).digest()
        counter += 1
    return bytes(out[:length])


def encrypt(text: str) -> str:
    key = _master()
    if not key:
        raise RuntimeError("master_key_yok")
    nonce = secrets.token_bytes(16)
    data = str(text).encode("utf-8")
    ks = _keystream(key, nonce, len(data))
    ct = bytes(a ^ b for a, b in zip(data, ks))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    return base64.urlsafe_b64encode(nonce + ct + tag).decode("ascii")


def decrypt(blob: str) -> str:
    key = _master()
    if not key:
        raise RuntimeError("master_key_yok")
    raw = base64.urlsafe_b64decode(str(blob).encode("ascii"))
    if len(raw) < 32:
        raise ValueError("kasabo-zuk")
    nonce, ct, tag = raw[:16], raw[16:-16], raw[-16:]
    expected = hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError("kasabo-zuk")
    ks = _keystream(key, nonce, len(ct))
    return bytes(a ^ b for a, b in zip(ct, ks)).decode("utf-8")


def _audit(event: str, detail: str = "") -> None:
    try:
        AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event,
               "detail": detail[:80], "live_allowed": False}
        with AUDIT_FILE.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def sakla(kullanici: str, sifre: str) -> bool:
    """Yeni/kısa ömürlü olmayan şifreyi kasaya yazar (düz metin YOK)."""
    try:
        accounts = auth._load_accounts()
        name = str(kullanici).strip().lower()
        if name not in accounts:
            return False
        accounts[name]["vault"] = encrypt(sifre)
        accounts[name]["vault_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        auth._save_accounts(accounts)
        _audit("vault_write", name)
        return True
    except (RuntimeError, ValueError, OSError):
        return False


def goster(kullanici: str, onay: str) -> dict[str, Any]:
    """Yönetici onayıyla kasadaki şifreyi açar (denetim kaydı tutulur)."""
    if str(onay).strip().upper() != "YONETICI-ONAYI":
        return {"ok": False, "reason": "yonetici_onayi_gerekli", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    accounts = auth._load_accounts()
    rec = accounts.get(str(kullanici).strip().lower()) or {}
    blob = rec.get("vault")
    if not blob:
        return {"ok": False, "reason": "kayitta_kasa_yok (eski PBKDF2 hash — kurtarılamaz)",
                "go": False, "verdict": "NO-GO", "live_allowed": False}
    try:
        sifre = decrypt(str(blob))
    except (ValueError, RuntimeError) as exc:
        return {"ok": False, "reason": str(exc)[:80], "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    _audit("vault_reveal", str(kullanici))
    return {"ok": True, "kullanici": str(kullanici), "sifre": sifre,
            "go": False, "verdict": "NO-GO", "live_allowed": False,
            "reason": "kasa açıldı; olay denetim kaydına yazıldı"}


def durum() -> dict[str, Any]:
    accounts = auth._load_accounts()
    vaultlu = sum(1 for r in accounts.values()
                  if isinstance(r, dict) and r.get("vault"))
    try:
        kayitlar = [json.loads(x) for x in
                    AUDIT_FILE.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        kayitlar = []
    return {"ok": True, "master_var": MASTER_FILE.exists(),
            "kasa_anahtari_uzunluk": len(_master()),
            "vaultlu_hesap": vaultlu, "toplam_hesap": len(accounts),
            "son_olaylar": kayitlar[-12:], "go": False, "verdict": "NO-GO",
            "live_allowed": False}
