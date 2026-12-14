"""OCO / KORUYUCU EMİR ÇİFTİ (bracket) — plan ve canlı bütünlük denetimi.

Bir pozisyonu koruyan iki bacak: STOP-LOSS ve TAKE-PROFIT (limit). OCO
mantığı: biri dolunca diğeri iptal edilir. Bu modül:
- ``plan``: iki bacağı kimlikleriyle planlar (emir GÖNDERMEZ),
- ``oco_durumu``: borsadaki açık emir listesinden her sembolde çiftin
  tam/eksik olup olmadığını denetler (salt okunur).

Gerçek gönderim/iptal emir kapısına aittir ve NO-GO'dur.
"""
from __future__ import annotations

import hashlib
import time
from typing import Any

STOP_TIPLERI = ("STOP_LOSS", "STOP_LOSS_LIMIT", "STOP_MARKET",
                "STOP", "TAKE_PROFIT_STOP")
TP_TIPLERI = ("TAKE_PROFIT", "TAKE_PROFIT_LIMIT", "TAKE_PROFIT_MARKET",
              "LIMIT", "LIMIT_MAKER")


def plan(symbol: str, side: str, qty: float, entry: float, stop: float,
         hedef: float | None = None) -> dict[str, Any]:
    """Koruyucu OCO çiftini planla (STOP + opsiyonel TP), emir göndermez."""
    from ui import exchange_protective as ep

    p = ep.plan(symbol, side, qty, entry, stop, take_profit=hedef)
    if not p.get("ok"):
        return p
    tohum = f"{p['symbol']}|{p['side']}|{p['qty']}|{p['entry_price']}|{time.time():.0f}"
    grup = "OCO-" + hashlib.sha256(tohum.encode()).hexdigest()[:10].upper()
    bacaklar = []
    for i, leg in enumerate(p.get("legs") or []):
        bacaklar.append({
            **leg,
            "bacak_id": f"{grup}-{i + 1}",
            "oco_grup": grup,
            "kardes": f"{grup}-{2 - i}" if len(p["legs"]) == 2 else None,
        })
    return {**p, "oco": True, "oco_grup": grup, "bacaklar": bacaklar,
            "iptal_kurali": "bir bacak dolunca kardeş bacak iptal edilir",
            "live_allowed": False, "go": False}


def _tip(emir: dict[str, Any]) -> str:
    return str(emir.get("type") or emir.get("orderType") or "").upper()


def oco_durumu(acik_emirler: list[Any] | None) -> dict[str, Any]:
    """Sembol başına koruyucu çift bütünlüğü (salt okunur, fail-closed)."""
    gruplar: dict[str, dict[str, list[str]]] = {}
    okunan = 0
    for e in acik_emirler or []:
        if not isinstance(e, dict):
            continue
        sym = str(e.get("symbol") or "").upper()
        if not sym:
            continue
        okunan += 1
        tip = _tip(e)
        kimlik = str(e.get("orderId") or e.get("id") or "")
        kayit = gruplar.setdefault(sym, {"stop": [], "tp": [], "diger": []})
        if any(t in tip for t in STOP_TIPLERI):
            kayit["stop"].append(kimlik)
        elif any(t in tip for t in TP_TIPLERI):
            kayit["tp"].append(kimlik)
        else:
            kayit["diger"].append(kimlik)
    semboller: list[dict[str, Any]] = []
    for sym, g in sorted(gruplar.items()):
        stop, tp = bool(g["stop"]), bool(g["tp"])
        durum = ("tam" if stop and tp else
                 "stop_eksik" if tp else
                 "tp_eksik" if stop else "koruyucu_yok")
        semboller.append({"symbol": sym, "durum": durum,
                          "stop": g["stop"], "tp": g["tp"],
                          "diger": g["diger"]})
    return {"ok": okunan > 0, "okunan": okunan, "semboller": semboller,
            "tam": sum(1 for s in semboller if s["durum"] == "tam"),
            "eksik": sum(1 for s in semboller if s["durum"] not in ("tam", "koruyucu_yok")),
            "verdict": "NO-GO", "live_allowed": False,
            "not": "salt okunur denetim; emir göndermez/iptal etmez"}


def analiz() -> dict[str, Any]:
    return {"model": "STOP-LOSS + TAKE-PROFIT çifti (OCO)",
            "verdict": "NO-GO", "live_allowed": False}


__all__ = ["STOP_TIPLERI", "TP_TIPLERI", "plan", "oco_durumu", "analiz"]
