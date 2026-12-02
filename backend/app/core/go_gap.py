# -*- coding: utf-8 -*-
"""GO açık hesap salt-okunur görünümü (Meta ::DEV43)."""
from __future__ import annotations

from typing import Any

from ui import go_gap as gg


def snapshot() -> dict[str, Any]:
    return gg.report()
