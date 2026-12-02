# -*- coding: utf-8 -*-
"""::DEV225 — Altın/gümüş için kağıt olasılık çalışması.

Kullanıcı sordu: "aynı al-tut-sat kuralını altın/gümüşte yapabilir misin?"
Bu modül Yahoo Finance'in anahtarsız kamusal geçmiş verisini okur
(GC=F altın, SI=F gümüş) ve mevcut "yükselişte tut / düşüşte sat"
motoruyla aynı kuralları uygular.

ÖNEMLİ: Madenler için gerçek komisyon/spread bilgimiz YOK. Maliyet,
kripto tarafından alınan muhafazakâr %0,6 tur maliyetiyle modellenir;
iyimser sınır olarak %0,2 de gösterilir. Bu bir KAĞIT araştırmadır;
emir YOK, gerçek maden alımı YOK, GO vermez.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Any

from ui import fee_model, order_gate, yukselis_takibi as yt

SEMBOLLER: dict[str, str] = {"ALTIN": "GC=F", "GUMUS": "SI=F"}
URL = ("https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
       "?range={range_}&interval={interval}")
RISK: dict[str, dict[str, Any]] = {
    "Temkinli": {"entry_p": 0.60, "slices": 2, "top_k": 2,
                 "trail_atr": 3.0, "down_p": 0.47},
    "Dengeli": {"entry_p": 0.56, "slices": 2, "top_k": 2,
                "trail_atr": 2.0, "down_p": 0.49},
    "Atak": {"entry_p": 0.52, "slices": 2, "top_k": 2,
             "trail_atr": 1.5, "down_p": 0.51},
}


def fetch(symbol: str = "GC=F", *, range_: str = "2y",
          interval: str = "1d") -> list[float]:
    """Anahtarsız kapanış serisi; hata/boş veri durumunda boş liste."""
    try:
        url = URL.format(sym=symbol, range_=range_, interval=interval)
        # Yahoo, başlıksız istekleri engelliyor; User-Agent zorunlu.
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (HSC paper research)"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        result = (payload.get("chart") or {}).get("result") or []
        if not result:
            return []
        quotes = result[0]["indicators"]["quote"][0]["close"]
        return [float(c) for c in quotes if c is not None and c > 0]
    except Exception:
        return []


def series(*, interval: str = "1d", range_: str = "2y") -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for ad, sembol in SEMBOLLER.items():
        prices = fetch(sembol, range_=range_, interval=interval)
        if len(prices) >= 120:
            out[ad] = prices
    return out


def evaluate(data: dict[str, list[float]] | None = None, *,
             cost_pct: float | None = None, risk: str = "Dengeli") -> dict[str, Any]:
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    if cost_pct is None:
        cost_pct = float(fee_model.from_config().get(
            "round_trip_taker_pct", 0)) * 100.0
    seri = data if data is not None else series()
    if len(seri) < 2:
        return {"ok": True, "ran": False, "reason": "maden verisi yok",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    r = yt.evaluate(seri, cost_pct=cost_pct,
                    **RISK.get(risk, RISK["Dengeli"]))
    return {**r, "cost_pct": round(cost_pct, 4), "risk": risk,
            "verdict": "NO-GO", "go": False, "live_allowed": False}
