# -*- coding: utf-8 -*-
"""İşlem geri bildirimi görünümü (Meta + Gemini ::DEV80) — salt okunur."""
from __future__ import annotations

from typing import Any

from ui import action_feedback as af


def card(action: str = "", ok: bool = True, detail: str = "") -> dict[str, Any]:
    return af.card(action, ok, detail)


def snapshot() -> dict[str, Any]:
    return af.snapshot()
