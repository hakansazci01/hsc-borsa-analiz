# -*- coding: utf-8 -*-
"""TELEFON KURULUM KODU — Meta ::DEV35.

PC IP:port'u kamera izni OLMADAN telefona aktarmak için kısa, doğrulanabilir
metin kodu. Yalnızca yapılandırma taşır; emir/secret YOK, NO-GO korunur.
"""
from __future__ import annotations

import base64
import socket
from typing import Any

PREFIX = "HSC1-"


def _checksum(payload: str) -> str:
    """Basit, iki dilde aynı hesaplanan hata kontrolü (kripto değil)."""
    total = sum((i + 1) * b for i, b in enumerate(payload.encode("ascii")))
    return format(total % 65536, "04X")


def encode(host: str, port: int = 8010) -> str:
    raw = f"{str(host).strip()}:{int(port)}"
    payload = base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")
    return f"{PREFIX}{payload}-{_checksum(payload)}"


def decode(code: str) -> dict[str, Any]:
    s = str(code or "").strip()
    if not s.upper().startswith(PREFIX):
        return {"ok": False, "reason": "kod_bicimi"}
    body = s[len(PREFIX):]
    if "-" not in body:
        return {"ok": False, "reason": "kod_bicimi"}
    payload, chk = body.rsplit("-", 1)
    if _checksum(payload).upper() != chk.upper():
        return {"ok": False, "reason": "kod_sahtesi"}
    try:
        padded = payload + "=" * (-len(payload) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        host, port_s = raw.rsplit(":", 1)
        port = int(port_s)
    except Exception:
        return {"ok": False, "reason": "kod_cozulemedi"}
    if not host or any(c.isspace() for c in host) or "://" in host:
        return {"ok": False, "reason": "host_gecersiz"}
    if not (0 < port <= 65535):
        return {"ok": False, "reason": "port_gecersiz"}
    return {"ok": True, "host": host, "port": port,
            "value": f"{host}:{port}", "live_allowed": False}


def lan_ip() -> str | None:
    """Yerel ağ IP'sini salt okunur keşfet (bağlantı açmaz)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 1))  #UDP: paket gönderilmez, sadece rota seçimi
        ip = s.getsockname()[0]
        s.close()
        return ip if ip and not ip.startswith("127.") else None
    except Exception:
        return None


def setup_code(port: int = 8010) -> dict[str, Any]:
    ip = lan_ip()
    return {"ok": bool(ip), "host": ip, "port": int(port),
            "code": encode(ip, port) if ip else None,
            "live_allowed": False,
            "reason": "kamera gerekmez; kodu telefona mesaj/e-posta ile gonderin"}
