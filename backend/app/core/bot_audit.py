# -*- coding: utf-8 -*-
"""Bot güvenlik denetimi görünümü (Meta ::DEV73) — salt okunur."""
from __future__ import annotations

from typing import Any

from ui import bot_audit as ba


def snapshot() -> dict[str, Any]:
    return ba.snapshot()
