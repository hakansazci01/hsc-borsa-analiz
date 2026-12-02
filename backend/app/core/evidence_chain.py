# -*- coding: utf-8 -*-
"""Kanıt zinciri görünümü (Meta ::DEV61) — salt okunur doğrulama."""
from __future__ import annotations

from typing import Any

from ui import evidence_chain as ec


def verify() -> dict[str, Any]:
    return ec.verify()


def write_report() -> dict[str, Any]:
    return ec.write_report()
