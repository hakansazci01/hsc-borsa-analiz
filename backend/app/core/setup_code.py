# -*- coding: utf-8 -*-
"""Kurulum kodu salt-okunur görünümü (Meta ::DEV35)."""
from __future__ import annotations

from typing import Any

from ui import setup_code as sc


def snapshot(port: int = 8010) -> dict[str, Any]:
    return sc.setup_code(port)
