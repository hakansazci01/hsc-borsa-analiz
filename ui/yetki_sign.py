# -*- coding: utf-8 -*-
"""OTONOM YETKİ İMZASI — HMAC-SHA256 (G2).

`users/otonom_yetki.json` ve `users/otonom_denetim.json` düz JSON'du. Diske
yazabilen biri `armed:true`, `verdict:"GO"`, `ok:true` alanlarını elle
yazıp gerçek emir kapısını açabilirdi. Artık iki dosya da imzalanır:

* ``schema``  : tanınan şema kimliği (``hsc.otonom-yetki/1``)
* ``sig_alg`` : ``HMAC-SHA256``
* ``sig``     : gövdenin kanonik JSON'u üzerinde HMAC-SHA256 (hex)

Anahtar, P0-10'daki sır altyapısından (``users/consent_secret`` veya
``HSC_CONSENT_SECRET``) AYRI bir HKDF-benzeri türetmeyle çıkar
(``info = b"hsc:otonom-yetki:v1"``). Kod içinde gömülü varsayılan anahtar
YOKTUR; sır yoksa imza ``None`` yazılır ve doğrulama KAPALI döner
(fail-closed).

HARD RULES: ağ çağrısı YOK, anahtar değeri asla loglanmaz/döndürülmez.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

SCHEMA = "hsc.otonom-yetki/1"
SIG_ALG = "HMAC-SHA256"

# Ayrık türetme parametreleri (edge imzasından FARKLI salt/info).
_HKDF_SALT = b"hsc-otonom-yetki-sig-v1"
_HKDF_INFO = b"hsc:otonom-yetki:v1"


def _secret() -> bytes | None:
    """Sır kaynağı: edge imzasıyla aynı yerel/ENV sır (değer döndürülmez)."""
    try:
        from ui import edge_sign

        return edge_sign._secret()
    except Exception:
        return None


def anahtar_var() -> bool:
    """İmza anahtarı mevcut mu? Değeri ASLA döndürülmez."""
    return _secret() is not None


def _anahtar() -> bytes | None:
    ikm = _secret()
    if ikm is None:
        return None
    prk = hmac.new(_HKDF_SALT, ikm, hashlib.sha256).digest()
    return hmac.new(prk, _HKDF_INFO + b"\x01", hashlib.sha256).digest()


def kanonik(govde: dict[str, Any]) -> bytes:
    """İmzalanacak metin: ``sig`` hariç kanonik JSON (sıralı, boşluksuz)."""
    temiz = {k: v for k, v in govde.items() if k != "sig"}
    return json.dumps(temiz, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str).encode("utf-8")


def imzala(govde: dict[str, Any]) -> dict[str, Any]:
    """Gövdeyi imzalar (yeni dict döner).

    Anahtar yoksa ``sig=None`` yazılır: dosya yazılabilir ama yetki KAPALI
    kalır (gömülü varsayılan anahtar yok).
    """
    if not isinstance(govde, dict):
        return {}
    cikti = {k: v for k, v in govde.items() if k != "sig"}
    cikti["schema"] = SCHEMA
    cikti["sig_alg"] = SIG_ALG
    key = _anahtar()
    cikti["sig"] = (hmac.new(key, kanonik(cikti), hashlib.sha256).hexdigest()
                    if key else None)
    return cikti


def dogrula(govde: dict[str, Any]) -> tuple[bool, str | None]:
    """İmza/şema denetimi. ``(gecerli, gerekce)`` döner; her eksik → False.

    Karşılaştırma ``hmac.compare_digest`` ile yapılır.
    """
    if not isinstance(govde, dict) or not govde:
        return False, "yetki dosyası boş"
    sema = str(govde.get("schema") or "")
    if sema != SCHEMA:
        return False, f"şema tanınmıyor ({sema or 'yok'} ≠ {SCHEMA})"
    if str(govde.get("sig_alg") or "") != SIG_ALG:
        return False, f"imza algoritması tanınmıyor ({govde.get('sig_alg') or 'yok'})"
    key = _anahtar()
    if key is None:
        return False, "imza anahtarı yok — fail-closed"
    sig = str(govde.get("sig") or "")
    if len(sig) != 64:
        return False, "imza yok/eksik (sig alanı)"
    beklenen = hmac.new(key, kanonik(govde), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(beklenen, sig):
        return False, "imza geçersiz (gövde değiştirilmiş veya yanlış anahtar)"
    return True, None


__all__ = ["SCHEMA", "SIG_ALG", "anahtar_var", "kanonik", "imzala", "dogrula"]
