"""2.3 — Oturum çerezi güvenliği: HttpOnly, SameSite=Strict, HTTPS'te Secure,
girişte yeni kimlik, çıkışta sunucu tarafı geçersizleştirme, eski çerez reddi."""
from __future__ import annotations

import secrets
import time
from typing import Any

COOKIE_ADI = "hsc_oturum"


class OturumDeposu:
    def __init__(self, ttl_sn: int = 12 * 3600):
        self.ttl = int(ttl_sn)
        self._aktif: dict[str, dict[str, Any]] = {}
        self._iptal: set[str] = set()

    def giris(self, kullanici: str) -> str:
        sid = secrets.token_urlsafe(32)
        self._aktif[sid] = {"kullanici": kullanici, "bas": time.time()}
        return sid

    def dogrula(self, sid: str | None) -> dict[str, Any] | None:
        if not sid or sid in self._iptal:
            return None
        o = self._aktif.get(sid)
        if not o or time.time() - o["bas"] >= self.ttl:
            self._aktif.pop(sid, None)
            return None
        return {"kullanici": o["kullanici"]}

    def cikis(self, sid: str | None) -> None:
        if not sid:
            return
        self._aktif.pop(sid, None)
        self._iptal.add(sid)

    def cerez(self, sid: str, *, https: bool = False) -> str:
        p = [f"{COOKIE_ADI}={sid}", "Path=/", "HttpOnly", "SameSite=Strict",
             f"Max-Age={self.ttl}"]
        if https:
            p.append("Secure")
        return "; ".join(p)

    def silme_cerezi(self, *, https: bool = False) -> str:
        p = [f"{COOKIE_ADI}=", "Path=/", "HttpOnly", "SameSite=Strict", "Max-Age=0"]
        if https:
            p.append("Secure")
        return "; ".join(p)


def cerez_ayristir(header: str | None) -> str | None:
    if not header:
        return None
    for parca in header.split(";"):
        k, _, v = parca.strip().partition("=")
        if k == COOKIE_ADI and v:
            return v
    return None
