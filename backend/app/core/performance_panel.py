# -*- coding: utf-8 -*-
"""Performans bütçesi paneli görünümü (Meta ::DEV57) — salt okunur."""
from __future__ import annotations

from typing import Any

from ui import performance_panel as pp


def snapshot() -> dict[str, Any]:
    return pp.snapshot()
