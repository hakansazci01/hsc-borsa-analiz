# -*- coding: utf-8 -*-
"""Kanıt arşivi görünümü (Meta ::DEV62) — salt okunur / kontrollü üretim."""
from __future__ import annotations

from typing import Any

from ui import evidence_archive as ea


def snapshot() -> dict[str, Any]:
    return ea.snapshot()


def build() -> dict[str, Any]:
    return ea.build()
