# -*- coding: utf-8 -*-
"""Deneme yapılandırması görünümü (Meta ::DEV52) — çalıştırma YOK."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from ui import experiment_config as ec


class ConfigIn(BaseModel):
    criterion: str = ""


def build(criterion: str = "") -> dict[str, Any]:
    return ec.build(criterion or None)


def save(criterion: str) -> dict[str, Any]:
    return ec.save(criterion or None)


def load(criterion: str) -> dict[str, Any]:
    return ec.load(criterion)


def nearest() -> dict[str, Any]:
    code = ec.nearest()
    return {"ok": True, "criterion": code, "go": False, "verdict": "NO-GO",
            "live_allowed": False}
