# -*- coding: utf-8 -*-
"""Kağıt üstü deney planı salt-okunur görünümü (Meta ::DEV44)."""
from __future__ import annotations

from typing import Any

from ui import experiment_plan as ep


def snapshot() -> dict[str, Any]:
    return ep.snapshot()


def validate(evidence: Any) -> dict[str, Any]:
    return ep.validate_evidence(evidence)
