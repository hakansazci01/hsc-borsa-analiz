# -*- coding: utf-8 -*-
"""Kanıt formu öneri görünümü (Meta ::DEV51) — önerir, KAYDETMEZ."""
from __future__ import annotations

from typing import Any

from ui import evidence_suggest as es


def suggest(criterion: str) -> dict[str, Any]:
    return es.suggest(criterion)
