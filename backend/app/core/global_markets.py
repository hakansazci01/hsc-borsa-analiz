# -*- coding: utf-8 -*-
"""Dünya borsaları görünümü (Meta ::DEV74) — salt okunur."""
from __future__ import annotations

from typing import Any

from ui import global_markets as gm


def snapshot() -> dict[str, Any]:
    return gm.snapshot()


def fetch(symbol: str) -> dict[str, Any]:
    return gm.fetch(symbol)


def validate() -> dict[str, Any]:
    return gm.validate()
