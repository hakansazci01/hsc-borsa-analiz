"""MALİYET SAPMASI KORUMASI — Meta GÖREV3 (salt okunur, fail-closed).

Gerçekleşen maliyet, beklenen %0,6'dan %0,2 puan (20 bp) fazla saparsa
sistem otomatik DURAKLAT. Brüt kâr asla kabul edilmez; veri yoksa fail-closed.

HARD RULES: emir YOK, ağ YOK, yazma YOK, canlı izin YOK.
"""

from __future__ import annotations

import math
from typing import Any

EXPECTED_PCT = 0.6
TOLERANCE_PCT = 0.2
RUN, PAUSE = "DEVAM", "DURAKLAT"


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def check(
    realized_pct: Any,
    expected_pct: Any = EXPECTED_PCT,
    tolerance_pct: Any = TOLERANCE_PCT,
) -> dict[str, Any]:
    """Maliyet sapması kararı — veri yoksa DURAKLAT."""
    realized = _finite(realized_pct)
    expected = _finite(expected_pct)
    tolerance = _finite(tolerance_pct)
    if realized is None or expected is None or tolerance is None:
        return {"ok": False, "action": PAUSE, "reason": "cost:veri_yok",
                "live_allowed": False}
    if tolerance < 0 or expected < 0 or realized < 0:
        return {"ok": False, "action": PAUSE, "reason": "cost:gecersiz_deger",
                "live_allowed": False}
    deviation = round(realized - expected, 8)
    breached = deviation > tolerance
    return {
        "ok": not breached,
        "action": PAUSE if breached else RUN,
        "realized_pct": realized, "expected_pct": expected,
        "tolerance_pct": tolerance, "deviation_pct": deviation,
        "reason": (f"cost:sapma>{tolerance}" if breached else ""),
        "live_allowed": False,
    }
