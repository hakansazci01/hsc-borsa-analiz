# -*- coding: utf-8 -*-
"""Adım 1 — merkezi yapılandırma. Secret ASLA logda/caption'da değil.

Anayasa v1.0 Bölüm 7: API key / şifre repoda ve logda YOK. DSN yalnızca
bağlantı için kullanılır; `safe_summary()` yalnızca "var mı" bilgisi döndürür.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Settings:
    timescale_dsn: str = ""
    redis_url: str = ""
    paper_only: bool = True
    live_allowed: bool = False


def get_settings() -> Settings:
    return Settings(
        timescale_dsn=os.environ.get("TIMESCALE_DSN", ""),
        redis_url=os.environ.get("REDIS_URL", ""),
    )


def safe_summary(settings: Any = None) -> dict[str, Any]:
    s = settings if settings is not None else get_settings()
    # DSN/URL değeri ASLA döndürülmez — şifre içerebilir.
    return {"timescale_configured": bool(str(s.timescale_dsn).strip()),
            "redis_configured": bool(str(s.redis_url).strip()),
            "paper_only": bool(s.paper_only),
            "live_allowed": bool(s.live_allowed)}
