# -*- coding: utf-8 -*-
"""EDGE KANITI İMZASI — HMAC-SHA256 (elle değiştirilmiş dosya kapıyı açamaz).

P0-10: ``users/edge_verdict.json`` düz JSON'du; ``go``/``dsr``/``pbo`` alanlarını
elle düzenleyen biri gerçek emir kapısını açabiliyordu. Artık kanıt dosyası:

* ``schema``      : tanınan şema kimliği (``hsc.edge_verdict/1``)
* ``produced_by`` : üretici modül + sürüm (``ui.edge_senkron v1.0.0``)
* ``produced_at`` : üretim zamanı (UTC ISO-8601)
* ``sig_alg``     : ``HMAC-SHA256``
* ``sig``         : gövdenin kanonik JSON'u üzerinde HMAC-SHA256 (hex)

İmzalanan metin: gövdeden ``sig`` çıkarıldıktan sonra
``json.dumps(gövde, sort_keys=True, separators=(",", ":"), ensure_ascii=False)``
ile üretilen UTF-8 bayt dizisi. Anahtar: mevcut onay sır altyapısındaki
``users/consent_secret`` (veya ``HSC_CONSENT_SECRET``) üzerinden HKDF-benzeri
AYRIK türetme (``info = b"hsc:edge-verdict:v1"``). Kod içinde gömülü varsayılan
anahtar YOKTUR; sır yoksa imza doğrulanamaz ve kapı KAPALI kalır (fail-closed).

HARD RULES: ağ çağrısı YOK, anahtar değeri asla loglanmaz/döndürülmez.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
# Onay zinciriyle AYNI sır dosyası (ui/consent_guard.SECRET_FILE ile aynı yol).
SECRET_FILE = ROOT / "users" / "consent_secret"
SECRET_ENV = "HSC_CONSENT_SECRET"

SCHEMA = "hsc.edge_verdict/1"
SIG_ALG = "HMAC-SHA256"
PRODUCER = "ui.edge_senkron"
PRODUCER_VERSION = "1.0.0"
MAX_AGE_DAYS = 7                     # kanıt tazelik eşiği (gün)

# Ayrık türetme parametreleri (HKDF extract+expand, tek blok = 32 bayt)
_HKDF_SALT = b"hsc-edge-verdict-sig-v1"
_HKDF_INFO = b"hsc:edge-verdict:v1"
MIN_SECRET_BYTES = 32

SIG_FIELDS = ("sig", "sig_alg", "produced_by", "produced_at", "schema")


def _secret() -> bytes | None:
    """Ortam değişkeni > yerel sır dosyası. YOKSA ``None`` (asla üretilmez)."""
    env = os.getenv(SECRET_ENV, "")
    if env:
        return env.encode("utf-8")
    try:
        data = SECRET_FILE.read_bytes()
    except OSError:
        return None
    return data if len(data) >= MIN_SECRET_BYTES else None


def anahtar_var() -> bool:
    """İmza anahtarı (sır) mevcut mu? Değeri ASLA döndürülmez."""
    return _secret() is not None


def _anahtar() -> bytes | None:
    """HKDF-benzeri ayrık türetme: consent sırrı → edge imza anahtarı."""
    ikm = _secret()
    if ikm is None:
        return None
    prk = hmac.new(_HKDF_SALT, ikm, hashlib.sha256).digest()
    return hmac.new(prk, _HKDF_INFO + b"\x01", hashlib.sha256).digest()


def kanonik(govde: dict[str, Any]) -> bytes:
    """İmzalanacak metin: ``sig`` hariç kanonik JSON (sıralı anahtar, boşluksuz)."""
    temiz = {k: v for k, v in govde.items() if k != "sig"}
    return json.dumps(temiz, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str).encode("utf-8")


def imzala(govde: dict[str, Any], *, simdi: datetime | None = None,
           uretici: str = PRODUCER,
           surum: str = PRODUCER_VERSION) -> dict[str, Any]:
    """Gövdeyi meta alanlarıyla birlikte imzalar (yeni dict döner).

    Anahtar yoksa ``sig=None`` yazılır: dosya yine yazılabilir ama kapı KAPALI
    kalır (fail-closed); gömülü varsayılan anahtar yok.
    """
    an = simdi or datetime.now(timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=timezone.utc)
    cikti = {k: v for k, v in govde.items() if k != "sig"}
    cikti.update({
        "schema": SCHEMA,
        "sig_alg": SIG_ALG,
        "produced_by": f"{uretici} v{surum}",
        "produced_at": an.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    key = _anahtar()
    cikti["sig"] = (hmac.new(key, kanonik(cikti), hashlib.sha256).hexdigest()
                    if key else None)
    return cikti


def _zaman(deger: Any) -> datetime | None:
    try:
        metin = str(deger).strip().replace("Z", "+00:00")
        ts = datetime.fromisoformat(metin)
    except (TypeError, ValueError):
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def dogrula(govde: dict[str, Any], *, simdi: datetime | None = None,
            max_yas_gun: int = MAX_AGE_DAYS) -> tuple[bool, str | None]:
    """İmza/şema/tazelik denetimi. ``(gecerli, gerekce)`` döner.

    Herhangi bir eksik/uyumsuzluk → ``False`` (fail-closed). Karşılaştırma
    ``hmac.compare_digest`` ile yapılır (zamanlama saldırısına kapalı).
    """
    if not isinstance(govde, dict) or not govde:
        return False, "edge kanıtı boş"
    sema = str(govde.get("schema") or "")
    if sema != SCHEMA:
        return False, f"şema tanınmıyor ({sema or 'yok'} ≠ {SCHEMA})"
    if str(govde.get("sig_alg") or "") != SIG_ALG:
        return False, f"imza algoritması tanınmıyor ({govde.get('sig_alg') or 'yok'})"
    # Anahtar yoksa hiçbir imza doğrulanamaz → fail-closed (gömülü anahtar YOK).
    key = _anahtar()
    if key is None:
        return False, ("imza anahtarı yok (users/consent_secret veya "
                       f"{SECRET_ENV}) — fail-closed")
    sig = str(govde.get("sig") or "")
    if not sig:
        return False, "imza yok (sig alanı boş)"
    if not str(govde.get("produced_by") or ""):
        return False, "produced_by yok — üretici kimliği belirsiz"
    uretim = _zaman(govde.get("produced_at"))
    if uretim is None:
        return False, "produced_at eksik/geçersiz"
    an = simdi or datetime.now(timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=timezone.utc)
    an = an.astimezone(timezone.utc)
    yas = an - uretim
    if yas < timedelta(0) - timedelta(minutes=5):
        return False, f"kanıt gelecek tarihli ({uretim.isoformat()})"
    if yas > timedelta(days=max(int(max_yas_gun), 0)):
        return False, (f"kanıt eski: {yas.total_seconds() / 3600:.0f} saat "
                       f"> {max_yas_gun} gün")
    beklenen = hmac.new(key, kanonik(govde), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(beklenen, sig):
        return False, "imza geçersiz (gövde değiştirilmiş veya yanlış anahtar)"
    return True, None


def dogrula_dosya(yol: str | Path | None = None, *,
                  simdi: datetime | None = None,
                  max_yas_gun: int = MAX_AGE_DAYS) -> tuple[bool, str | None]:
    """Dosyayı okuyup doğrular (bozuk/eksik dosya → kapalı)."""
    hedef = Path(yol) if yol is not None else (ROOT / "users" / "edge_verdict.json")
    try:
        govde = json.loads(hedef.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, "edge kanıt dosyası yok/bozuk"
    return dogrula(govde, simdi=simdi, max_yas_gun=max_yas_gun)


def yaz_atomik(yol: str | Path, govde: dict[str, Any]) -> None:
    """Geçici dosya + ``os.replace`` — yarım dosya kapıyı kilitlemez."""
    import contextlib
    import tempfile

    p = Path(yol)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(govde, fh, ensure_ascii=False, indent=2, allow_nan=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def zaman_damgasi(simdi: datetime | None = None) -> str:
    an = simdi or datetime.now(timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=timezone.utc)
    return an.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = ["SCHEMA", "SIG_ALG", "MAX_AGE_DAYS", "anahtar_var", "kanonik",
           "imzala", "dogrula", "dogrula_dosya", "yaz_atomik", "zaman_damgasi",
           "SECRET_FILE"]
