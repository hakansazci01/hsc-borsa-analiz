# -*- coding: utf-8 -*-
"""Güvenli kurulum köprüsü salt-okunur/kontrollü görünümü (Meta ::DEV47)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from ui import install_bridge as ib


class InstallLinkIn(BaseModel):
    target: str = "mobile"
    phone: str = ""
    ttl_sec: int = ib.DEFAULT_TTL
    port: int = 8010


class DeviceCommandIn(BaseModel):
    action: str = ""
    target: str = ""
    from_device: str = "windows"


def snapshot(limit: int = 20) -> dict[str, Any]:
    return ib.snapshot(limit)


def status(limit: int = 20) -> dict[str, Any]:
    return ib.status(limit)


def manifest() -> dict[str, Any]:
    return ib.manifest()


def issue(target: str, phone: str, ttl_sec: int, port: int) -> dict[str, Any]:
    return ib.issue(target, phone, ttl_sec, port)


def verify(token: str) -> dict[str, Any]:
    return ib.verify(token)


def consume(token: str) -> dict[str, Any]:
    return ib.consume(token)


def apk_path() -> str | None:
    p = ib.apk_path()
    return str(p) if p is not None else None
