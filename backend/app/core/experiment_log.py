# -*- coding: utf-8 -*-
"""Kağıt üstü deney kayıt defteri görünümü (Meta ::DEV45).

Yazma yalnızca kullanıcı kanıtı içindir: backtest çalıştırılmaz, emir YOK.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from ui import experiment_log as el


class ExperimentRunIn(BaseModel):
    evidence: dict[str, Any] = {}
    actor: str = "user"


def snapshot(limit: int = 20) -> dict[str, Any]:
    return el.snapshot(limit)


def record(evidence: Any, actor: str = "user") -> dict[str, Any]:
    return el.record(evidence, actor)


def audit() -> dict[str, Any]:
    return el.audit()
