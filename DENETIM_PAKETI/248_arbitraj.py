# -*- coding: utf-8 -*-
"""::DEV238 — Borsalar arası arbitraj TARAYICI (kağıt, emir YOK).

BTC/USD için Binance, Coinbase ve Kraken'in anahtarsız kamuya açık
alış/satış fiyatlarını okur; "düşük ask'tan al, yüksek bid'e sat"
farkını iki taraflı komisyon ve kayma sonrası net olarak hesaplar.

Gerçek arbitraj için eş zamanlı transfer/likidite altyapısı gerekir;
bu modül yalnızca fırsatı ölçer ve sinyal üretir. GO vermez.
"""
from __future__ import annotations

import json
import urllib.request
from itertools import combinations
from typing import Any

from ui import order_gate

URLS = {
    "Binance": "https://api.binance.com/api/v3/ticker/bookTicker?symbol=BTCUSDT",
    "Coinbase": "https://api.exchange.coinbase.com/products/BTC-USD/ticker",
    "Kraken": "https://api.kraken.com/0/public/Ticker?pair=XBTUSD",
}


def _get(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url,
                                 headers={"User-Agent": "Mozilla/5.0 (HSC paper)"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fiyatlar() -> dict[str, tuple[float, float]]:
    """Venü → (bid, ask). Hata/bozuk veri varsa o venü atlanır."""
    out: dict[str, tuple[float, float]] = {}
    for name, url in URLS.items():
        try:
            d = _get(url)
            if name == "Binance":
                bid, ask = float(d["bidPrice"]), float(d["askPrice"])
            elif name == "Coinbase":
                bid, ask = float(d["bid"]), float(d["ask"])
            else:
                r = d["result"]["XXBTZUSD"]
                bid, ask = float(r["b"][0]), float(r["a"][0])
            if bid > 0 and ask >= bid:
                out[name] = (bid, ask)
        except Exception:
            continue
    return out


def tara(quotes: dict[str, tuple[float, float]] | None = None, *,
         fee_pct: float = 0.10, slip_pct: float = 0.02,
         min_net_pct: float = 0.05) -> dict[str, Any]:
    """Çiftler arası brüt/net arbitraj farkını hesapla."""
    gate = order_gate.status()
    if not gate.get("paper_only") or gate.get("live_allowed"):
        return {"ok": True, "ran": False, "reason": "emir kapısı açık",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    q = quotes if quotes is not None else fiyatlar()
    if len(q) < 2:
        return {"ok": True, "ran": False, "reason": "yeterli borsa yok",
                "verdict": "NO-GO", "go": False, "live_allowed": False}
    satirlar: list[dict[str, Any]] = []
    for a, b in combinations(sorted(q), 2):
        ask_dusuk = min(q[a][1], q[b][1])
        yuksek_bid = max(q[a][0], q[b][0])
        alici = a if q[a][1] <= q[b][1] else b
        satan = b if alici == a else a
        brut = (yuksek_bid / ask_dusuk - 1.0) * 100.0
        net = brut - 2.0 * float(fee_pct) - 2.0 * float(slip_pct)
        satirlar.append({"alis_borsasi": alici, "satis_borsasi": satan,
                         "alis_ask": round(ask_dusuk, 4),
                         "satis_bid": round(yuksek_bid, 4),
                         "brut_pct": round(brut, 6),
                         "net_pct": round(net, 6),
                         "sinyal": "VAR" if net >= float(min_net_pct) else "YOK"})
    return {"ok": True, "ran": True, "quotes": len(q), "rows": satirlar,
            "order_sent": False, "verdict": "NO-GO", "go": False,
            "live_allowed": False}
