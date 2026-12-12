"""YASAL ONAY KAYDI (F3) — kullanım koşulları, gizlilik ve risk uyarısı kabulü.

- Kayıt olurken onay ZORUNLUDUR (arayüz).
- Onay, kullanıcı bazlı append-only JSONL defterine yazılır:
  ``users/legal_accept.jsonl`` · {user, at, versiyon, maddeler, ozet}
- Metin sürümü değişirse onay YENİDEN istenir (eski onay yeni metni kapsamaz).
- Emir üretmez, kapıyı açmaz; yalnızca hukuki kayıt tutar.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import time
from typing import Any

from ui import auth

#: Metin setinin sürümü (docs/YASAL_METINLER.md değişince artırılır).
SURUM = "2026-12-12"
MADDELER = ("kullanim_kosullari", "gizlilik", "risk_uyarisi")
DOKUMAN = "docs/YASAL_METINLER.md"


def _yol() -> pathlib.Path:
    return pathlib.Path(auth.USERS_DIR) / "legal_accept.jsonl"


def ozet() -> str:
    """Sürüm + maddelerin kısa SHA256 özeti (metin kimliği)."""
    ham = SURUM + "|" + "|".join(MADDELER)
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()[:16]


def _kayitlar(user: str) -> list[dict[str, Any]]:
    try:
        satirlar = _yol().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for s in satirlar:
        try:
            r = json.loads(s)
        except ValueError:
            continue
        if isinstance(r, dict) and str(r.get("user")) == str(user):
            out.append(r)
    return out


def durum(user: str) -> dict[str, Any]:
    """Kullanıcının güncel metin için onayı var mı?"""
    son = (_kayitlar(user) or [None])[-1]
    kabul = bool(son and son.get("versiyon") == SURUM)
    return {"user": str(user), "kabul": kabul,
            "versiyon": (son or {}).get("versiyon"),
            "at": (son or {}).get("at"),
            "gerekli_surum": SURUM,
            "dokuman": DOKUMAN,
            "live_allowed": False, "go": False}


def gerekli(user: str) -> bool:
    """Onay gerekli mi? (misafir/boş kullanıcı için değil)."""
    ad = str(user or "").strip()
    if not ad or ad == "misafir":
        return False
    return not durum(ad)["kabul"]


def kabul_et(user: str, *, maddeler: tuple[str, ...] | None = None) -> dict[str, Any]:
    """Onayı kaydet (append-only). Boş kullanıcı reddedilir."""
    ad = str(user or "").strip()
    if not ad:
        return {"ok": False, "reason": "kullanici_yok", "live_allowed": False}
    secili = tuple(maddeler or MADDELER)
    eksik = [m for m in MADDELER if m not in secili]
    if eksik:
        return {"ok": False, "reason": "eksik_madde", "eksik": eksik,
                "live_allowed": False}
    kayit = {"user": ad, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "ts": time.time(), "versiyon": SURUM,
             "maddeler": list(MADDELER), "ozet": ozet(),
             "live_allowed": False}
    yol = _yol()
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return {"ok": True, **durum(ad)}


__all__ = ["SURUM", "MADDELER", "DOKUMAN", "ozet", "durum", "gerekli", "kabul_et"]
