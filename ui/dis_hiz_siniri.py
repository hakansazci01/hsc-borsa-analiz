"""B.6 — Dış istek hız sınırı + 429/Retry-After yönetimi.

Saat ve istemci enjekte edilir; testlerde gerçek bekleme/ağ YOKTUR.
"""
from __future__ import annotations

import time
from typing import Any, Callable


class DisIstekSiniri:
    def __init__(self, limit: int = 10, pencere_sn: float = 60.0,
                 varsayilan_retry_sn: float = 5.0,
                 simdi_fn: Callable[[], float] = time.monotonic) -> None:
        self.limit = max(1, int(limit))
        self.pencere_sn = max(0.1, float(pencere_sn))
        self.varsayilan_retry_sn = max(0.0, float(varsayilan_retry_sn))
        self.simdi_fn = simdi_fn
        self._anlar: list[float] = []
        self._bloke_bitis: float = 0.0

    def _temizle(self, an: float) -> None:
        esik = an - self.pencere_sn
        self._anlar = [t for t in self._anlar if t > esik]

    def izin_ver(self) -> dict[str, Any]:
        an = float(self.simdi_fn())
        if self._bloke_bitis > an:
            return {"izin": False, "neden": "429_bloke",
                    "retry_after": round(self._bloke_bitis - an, 3)}
        self._temizle(an)
        if len(self._anlar) >= self.limit:
            bekle = round(self._anlar[0] + self.pencere_sn - an, 3)
            return {"izin": False, "neden": "hiz_siniri", "retry_after": max(0.0, bekle)}
        self._anlar.append(an)
        return {"izin": True, "neden": "", "retry_after": 0.0}

    def yanit_isle(self, status: int, headers: dict[str, Any] | None = None) -> dict[str, Any]:
        h = {str(k).lower(): v for k, v in (headers or {}).items()}
        if int(status) in (429, 418, 503):
            bekle = self.varsayilan_retry_sn
            ham = h.get("retry-after", h.get("retry_after"))
            try:
                if ham is not None and str(ham).strip():
                    bekle = max(0.0, float(ham))
            except (TypeError, ValueError):
                bekle = self.varsayilan_retry_sn
            an = float(self.simdi_fn())
            self._bloke_bitis = max(self._bloke_bitis, an + bekle)
            return {"ok": False, "status": int(status), "retry_after": bekle,
                    "bloke": True}
        return {"ok": 200 <= int(status) < 300, "status": int(status),
                "retry_after": 0.0, "bloke": False}

    def istek_yap(self, istemci: Callable[[], Any]) -> dict[str, Any]:
        iz = self.izin_ver()
        if not iz["izin"]:
            return {"ok": False, "gonderilmedi": True, **iz}
        try:
            yanit = istemci()
        except Exception as exc:  # noqa: BLE001
            status = int(getattr(exc, "code", 0) or 0)
            headers = getattr(exc, "headers", None) or {}
            if status:
                islenmis = self.yanit_isle(status, dict(headers))
                return {"ok": False, "gonderilmedi": False, "hata": type(exc).__name__,
                        **islenmis}
            return {"ok": False, "gonderilmedi": False, "hata": type(exc).__name__}
        status = int((yanit or {}).get("status", 200))
        headers = (yanit or {}).get("headers") or {}
        islenmis = self.yanit_isle(status, headers)
        return {"ok": islenmis["ok"], "gonderilmedi": False,
                "yanit": yanit, **islenmis}
