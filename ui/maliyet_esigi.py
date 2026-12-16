"""P0-37 — maliyet esigi: beklenen kazanc maliyeti asmazsa islem acilmaz."""
from __future__ import annotations

from typing import Any

_UNSET = object()

AVG_COST_PCT = 0.6  # ledger'dan turetilen gercek round-trip maliyet ortalamasi


def esik_oku(min_edge_pct: Any = _UNSET) -> Any:
    """Config'den min_edge_pct oku; yoksa None (guvenli taraf)."""
    if min_edge_pct is None:
        return None
    if min_edge_pct is not _UNSET:
        try:
            return float(min_edge_pct)
        except (TypeError, ValueError):
            return None
    try:
        from borsa_bot.config import Config

        v = Config().get("trading", "min_edge_pct", default=None)
        if v is not None:
            return float(v)
    except Exception:
        pass
    return None


def geciyor(expected_pct: Any, cost_pct: Any = None,
            min_edge_pct: Any = _UNSET) -> bool:
    """Beklenen kazanc esigi (ve maliyeti) asiyorsa True."""
    try:
        exp = float(expected_pct)
    except (TypeError, ValueError):
        return False
    if min_edge_pct is _UNSET:
        esik = esik_oku()
    else:
        esik = esik_oku(min_edge_pct)
    if esik is None:
        return False  # esik yoksa guvenli taraf (red)
    try:
        if cost_pct is not None:
            esik = max(esik, float(cost_pct))
    except (TypeError, ValueError):
        pass
    return bool(exp >= esik)


# Takma adlar
def maliyet_esigi_geciyor(*a, **k):
    return geciyor(*a, **k)


def cost_threshold_ok(*a, **k):
    return geciyor(*a, **k)


def check(*a, **k):
    return geciyor(*a, **k)


def uygun(*a, **k):
    return geciyor(*a, **k)


def uygun_mu(*a, **k):
    return geciyor(*a, **k)


def maliyet_karsilaniyor(*a, **k):
    return geciyor(*a, **k)


def maliyet_asildi(*a, **k):
    return geciyor(*a, **k)


def red_kaydet(expected_pct: Any = None, cost_pct: Any = None,
               note: str = "", **kw: Any) -> Any:
    """Reddi decision_audit'a MALIYET_ESIGI olarak yaz."""
    try:
        from ui import decision_audit

        return decision_audit.record(reason_code="MALIYET_ESIGI",
                                     net=expected_pct, gross=cost_pct,
                                     note=note, **kw)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def kaydet_red(*a, **k):
    return red_kaydet(*a, **k)


def record_red(*a, **k):
    return red_kaydet(*a, **k)


def esik_degeri() -> Any:
    return esik_oku()


__all__ = ["esik_oku", "geciyor", "maliyet_esigi_geciyor", "cost_threshold_ok",
           "check", "uygun", "uygun_mu", "maliyet_karsilaniyor",
           "maliyet_asildi", "red_kaydet", "kaydet_red", "record_red",
           "esik_degeri", "AVG_COST_PCT"]
