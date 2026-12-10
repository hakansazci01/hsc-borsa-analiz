"""P0-13 — FastAPI tarafının TEK P&L kaynağına köprüsü (salt okunur).

Endpoint'ler sayı üretmez: ``ui.pnl_source.pnl_snapshot`` ne dönerse onu
döndürür. Böylece Streamlit paneli ile API aynı portföy için aynı rakamı
gösterir; kaynak okunamazsa iki taraf da ``veri="yok"`` + neden döner.
"""

from __future__ import annotations

from typing import Any

from ui.pnl_source import FIELDS, SOURCE, pnl_snapshot


def snapshot(**kwargs: Any) -> dict[str, Any]:
    """Streamlit tarafıyla AYNI şema ve AYNI sayılar."""
    return pnl_snapshot(**kwargs)


__all__ = ["FIELDS", "SOURCE", "snapshot", "pnl_snapshot"]
