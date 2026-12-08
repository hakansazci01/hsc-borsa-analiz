"""P0-18 — ŞİFRELİ ZARF: sırları yedekte kullanıcı parolasıyla şifrele/aç.

Yöntem: **AES-256-GCM** (AEAD, bütünlük + kimlik doğrulama) + **scrypt** KDF.
Zarf kendini tanımlar; parola zarfın HİÇBİR alanına yazılmaz.

Zarf (tek satır JSON, tüm alanlar AAD'ye bağlıdır)::

    {"magic":"HSC-SIFRELI-YEDEK","v":1,"kdf":"scrypt","n":16384,"r":8,"p":1,
     "dklen":32,"salt":"<b64>","nonce":"<b64>","baglam":"backup_...", "ct":"<b64>"}

``salt`` ve ``nonce`` her zarf için rastgeledir → aynı sır iki yedekte farklı
şifreli metin üretir. ``ct`` dışındaki tüm alanlar AAD'dir: başlık (KDF adı,
parametreler, salt, nonce, bağlam) oynanırsa GCM etiketi doğrulanmaz.
AEAD **tag**'i AES-GCM sözleşmesi gereği ``ct``'nin son 16 baytıdır (ayrı alan
yok); bu yüzden ``ct`` tek başına açılamaz, anahtar olmadan taklit edilemez.

HARD RULES: parola log'a/çıktıya/diske yazılmaz; ağ çağrısı yok.
"""

from __future__ import annotations

import base64
import json
import secrets
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = "HSC-SIFRELI-YEDEK"
VERSION = 1
KDF = "scrypt"
SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1
DKLEN = 32
SALT_LEN = 16
NONCE_LEN = 12
TAG_LEN = 16
#: KDF parametreleri okunurken kabul edilen sınırlar (kötü niyetli zarf → DoS yok).
_N_MIN, _N_MAX = 2 ** 10, 2 ** 20
_R_MAX, _P_MAX = 32, 16


class ZarfHatasi(Exception):
    """Zarf biçimi/başlığı geçersiz — çözme DENENMEDİ."""

    def __init__(self, kod: str):
        super().__init__(kod)
        self.kod = kod


class SifreHatasi(Exception):
    """AEAD doğrulaması başarısız: parola yanlış ya da şifreli metin oynanmış."""

    def __init__(self, kod: str = "sifre_yanlis"):
        super().__init__(kod)
        self.kod = kod


REASON_CODES: tuple[str, ...] = (
    "parola_yok",
    "sifre_yanlis",
    "sifreli_metin_bozuk",
    "zarf_gecersiz",
    "zarf_surumu_desteklenmiyor",
    "baglam_uyusmuyor",
)


def parametreler() -> dict[str, Any]:
    """Şifreleme parametreleri (parola/salt YOK) — panel ve denetim için."""
    return {"v": VERSION, "kdf": KDF, "n": SCRYPT_N, "r": SCRYPT_R,
            "p": SCRYPT_P, "dklen": DKLEN, "algoritma": "AES-256-GCM",
            "salt_bayt": SALT_LEN, "nonce_bayt": NONCE_LEN,
            "tag_bayt": TAG_LEN, "tag_konumu": "ct sonu (GCM standardı)"}


def _b64(veri: bytes) -> str:
    return base64.b64encode(veri).decode("ascii")


def _unb64(metin: Any) -> bytes:
    if not isinstance(metin, str) or not metin:
        raise ZarfHatasi("zarf_gecersiz")
    try:
        return base64.b64decode(metin.encode("ascii"), validate=True)
    except Exception as exc:  # noqa: BLE001 — her kodlama hatası aynı kapıya
        raise ZarfHatasi("zarf_gecersiz") from exc


def _parola(parola: Any) -> bytes:
    if not isinstance(parola, str) or not parola.strip():
        raise ZarfHatasi("parola_yok")
    # PEP 332: parola baytlara UTF-8 ile çevrilir; diske yazılmaz.
    return parola.encode("utf-8")


def _kdf(parola: bytes, salt: bytes, *, n: int, r: int, p: int, dklen: int) -> bytes:
    return Scrypt(salt=salt, length=dklen, n=n, r=r, p=p).derive(parola)


def _aad(baslik: dict[str, Any]) -> bytes:
    return json.dumps(baslik, sort_keys=True, separators=(",", ":")).encode("utf-8")


def zarf_olustur(veri: bytes, parola: Any, *, baglam: str = "",
                 n: int = SCRYPT_N, r: int = SCRYPT_R,
                 p: int = SCRYPT_P) -> bytes:
    """``veri``'yi paroladan türetilen anahtarla şifrele; zarf baytlarını döndür."""
    anahtar_parola = _parola(parola)
    if not isinstance(veri, (bytes, bytearray)):
        raise ZarfHatasi("veri_gecersiz")
    salt = secrets.token_bytes(SALT_LEN)
    nonce = secrets.token_bytes(NONCE_LEN)
    salt_b, nonce_b = _b64(salt), _b64(nonce)
    baslik: dict[str, Any] = {
        "magic": MAGIC, "v": VERSION, "kdf": KDF,
        # Parametreler sayı olarak yazılır (str değil) — karşılaştırma kesin.
        "n": int(n), "r": int(r), "p": int(p), "dklen": DKLEN,
        "salt": salt_b, "nonce": nonce_b, "baglam": str(baglam),
    }
    anahtar = _kdf(anahtar_parola, salt, n=int(n), r=int(r), p=int(p),
                   dklen=DKLEN)
    ct = AESGCM(anahtar).encrypt(nonce, bytes(veri), _aad(baslik))
    zarf = {**baslik, "ct": _b64(ct)}
    return (json.dumps(zarf, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def baslik_oku(zarf: bytes | str) -> dict[str, Any]:
    """Doğrulanmış başlık (``ct`` hariç) — parola gerekmez, sır sızdırmaz."""
    if isinstance(zarf, str):
        zarf = zarf.encode("utf-8")
    try:
        govde = json.loads(bytes(zarf).decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ZarfHatasi("sifreli_metin_bozuk") from exc
    if not isinstance(govde, dict):
        raise ZarfHatasi("zarf_gecersiz")
    if govde.get("magic") != MAGIC:
        raise ZarfHatasi("zarf_gecersiz")
    if int(govde.get("v", 0) or 0) != VERSION:
        raise ZarfHatasi("zarf_surumu_desteklenmiyor")
    if govde.get("kdf") != KDF:
        raise ZarfHatasi("zarf_gecersiz")
    try:
        n, r, p = int(govde["n"]), int(govde["r"]), int(govde["p"])
        dklen = int(govde["dklen"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ZarfHatasi("zarf_gecersiz") from exc
    if not (_N_MIN <= n <= _N_MAX and 1 <= r <= _R_MAX and 1 <= p <= _P_MAX
            and dklen == DKLEN):
        raise ZarfHatasi("zarf_gecersiz")
    if not govde.get("ct"):
        raise ZarfHatasi("zarf_gecersiz")
    return {k: v for k, v in govde.items() if k != "ct"}


def zarf_ac(zarf: bytes | str, parola: Any, *, baglam: str | None = None) -> bytes:
    """Zarfı çöz. Yanlış parola/oynanmış metin → ``SifreHatasi`` (hiçbir şey yazılmaz)."""
    baslik = baslik_oku(zarf)
    anahtar_parola = _parola(parola)
    if baglam is not None and str(baslik.get("baglam") or "") != str(baglam):
        raise ZarfHatasi("baglam_uyusmuyor")
    govde = json.loads(bytes(zarf if isinstance(zarf, (bytes, bytearray))
                             else str(zarf).encode("utf-8")).decode("utf-8"))
    salt = _unb64(baslik["salt"])
    nonce = _unb64(baslik["nonce"])
    if len(salt) != SALT_LEN or len(nonce) != NONCE_LEN:
        raise ZarfHatasi("zarf_gecersiz")
    ct = _unb64(govde.get("ct"))
    anahtar = _kdf(anahtar_parola, salt, n=int(baslik["n"]), r=int(baslik["r"]),
                   p=int(baslik["p"]), dklen=int(baslik["dklen"]))
    try:
        return AESGCM(anahtar).decrypt(nonce, ct, _aad(baslik))
    except InvalidTag as exc:
        # Yalnız iki olasılık var ve ayırt edilemez: yanlış parola | oynanmış metin.
        raise SifreHatasi("sifre_yanlis") from exc
