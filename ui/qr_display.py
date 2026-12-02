# -*- coding: utf-8 -*-
"""GERÇEK QR GÖRSELİ — Meta ::DEV50.

Windows tarafında kurulum bağlantısı ve `HSC1-...` kurulum kodu için QR çizer.
Telefonda KAMERA İZNİ GEREKMEZ: kullanıcı kendi kamera uygulamasıyla tarar
veya metin kodu yapıştırmaya devam eder. Hiçbir durum değiştirmez, emir YOK.
"""
from __future__ import annotations

import io
from typing import Any

try:
    import segno
except Exception:  # fail-closed: kütüphane yoksa görsel üretilmez
    segno = None  # type: ignore[assignment]

MAX_CHARS = 1800


def png(text: Any, scale: int = 4) -> bytes | None:
    """Metni QR PNG olarak çizer; bozuksa None (fail-closed)."""
    if segno is None or not isinstance(text, str) or not text.strip():
        return None
    s = text.strip()
    if len(s) > MAX_CHARS:
        return None
    try:
        qr = segno.make(s, error="m")
        buf = io.BytesIO()
        qr.save(buf, kind="png", scale=max(1, min(10, int(scale))), border=2)
        data = buf.getvalue()
        return data if data[:8] == b"\x89PNG\r\n\x1a\n" else None
    except Exception:
        return None


def qr_for_link(url: Any) -> bytes | None:
    if not isinstance(url, str) or "/install/download?t=" not in url:
        return None  # yalnızca gerçek kurulum bağlantıları
    return png(url)


def qr_for_setup_code(code: Any) -> bytes | None:
    if not isinstance(code, str) or not code.startswith("HSC1-"):
        return None  # yalnızca doğru biçimli kurulum kodu
    return png(code)


def audit() -> dict[str, Any]:
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "encoder": "segno" if segno is not None else "yok",
            "reason": ("QR yalnızca görsel çizimdir; kamera izni istenmez, "
                       "hiçbir kurulum otomatik başlatılmaz")}
