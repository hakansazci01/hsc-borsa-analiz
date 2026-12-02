# -*- coding: utf-8 -*-
"""DÜNYA BORSALARI — Meta ::DEV74 (araştırma destekli).

Yahoo Finance sonekleriyle 30 borsa, bölge → borsa → sembol iç içe yapı.
Anahtar YOK (yfinance ücretsiz). Salt okunur; emir YOK, GO YOK, NO-GO.
"""
from __future__ import annotations

from typing import Any

# (kod, ad, bölge, sonek, semboller) — Yahoo Finance sonekleriyle doğrulanır.
EXCHANGES: tuple[tuple[str, str, str, str, tuple[str, ...]], ...] = (
    ("NYSE", "New York Stock Exchange", "Kuzey Amerika", "", ("AAPL", "MSFT", "JPM")),
    ("NASDAQ", "NASDAQ", "Kuzey Amerika", "", ("NVDA", "GOOGL", "AMZN")),
    ("TSX", "Toronto", "Kuzey Amerika", ".TO", ("RY", "TD", "SHOP")),
    ("BIST", "Borsa İstanbul", "Avrupa", ".IS", ("THYAO", "ASELS", "BIMAS")),
    ("LSE", "London Stock Exchange", "Avrupa", ".L", ("VOD", "HSBA", "BP")),
    ("XETRA", "Deutsche Börse Xetra", "Avrupa", ".DE", ("SAP", "BMW", "DTE")),
    ("EURONEXT-PA", "Euronext Paris", "Avrupa", ".PA", ("AIR", "MC", "SAN")),
    ("SIX", "Swiss Exchange", "Avrupa", ".SW", ("NESN", "ROG", "NOVN")),
    ("EURONEXT-AS", "Euronext Amsterdam", "Avrupa", ".AS", ("ASML", "PHIA", "UNA")),
    ("BORSA-IT", "Borsa Italiana", "Avrupa", ".MI", ("ENI", "UCG", "ISP")),
    ("BME", "Bolsa de Madrid", "Avrupa", ".MC", ("ITX", "SAN", "IBE")),
    ("OMX-ST", "Nasdaq Stockholm", "Avrupa", ".ST", ("ERIC-B", "VOLV-B", "ATCO-A")),
    ("OMX-HE", "Nasdaq Helsinki", "Avrupa", ".HE", ("NOKIA", "KONE", "UPM")),
    ("OBX", "Oslo Børs", "Avrupa", ".OL", ("EQNR", "DNO", "NHY")),
    ("GPW", "Warsaw Stock Exchange", "Avrupa", ".WA", ("PKO", "PGE", "KGH")),
    ("WIENER", "Wiener Börse", "Avrupa", ".VI", ("OMV", "RBI", "VER")),
    ("TSE", "Tokyo Stock Exchange", "Asya-Pasifik", ".T", ("7203", "6758", "8306")),
    ("HKEX", "Hong Kong", "Asya-Pasifik", ".HK", ("0700", "9988", "2318")),
    ("NSE", "NSE India", "Asya-Pasifik", ".NS", ("RELIANCE", "TCS", "INFY")),
    ("KRX", "Korea Exchange", "Asya-Pasifik", ".KS", ("005930", "000660", "035420")),
    ("TWSE", "Taiwan Weighted", "Asya-Pasifik", ".TW", ("2330", "2317", "2454")),
    ("ASX", "Australian Securities", "Asya-Pasifik", ".AX", ("BHP", "CBA", "CSL")),
    ("SSE", "Shanghai Stock Exchange", "Asya-Pasifik", ".SS", ("600519", "601318", "600036")),
    ("SZSE", "Shenzhen Stock Exchange", "Asya-Pasifik", ".SZ", ("000001", "000858", "000333")),
    ("SGX", "Singapore Exchange", "Asya-Pasifik", ".SI", ("D05", "O39", "U11")),
    ("SET", "Stock Exchange of Thailand", "Asya-Pasifik", ".BK", ("PTT", "SCB", "CPALL")),
    ("IDX", "Indonesia Stock Exchange", "Asya-Pasifik", ".JK", ("BBCA", "BBRI", "TLKM")),
    ("B3", "B3 São Paulo", "Güney Amerika", ".SA", ("PETR4", "VALE3", "ITUB4")),
    ("BMV", "Bolsa Mexicana", "Güney Amerika", ".MX", ("AMX", "WALMEX", "GFNORTEO")),
    ("JSE", "Johannesburg Stock Exchange", "Afrika", ".J", ("ABG", "SNV", "NPN")),
)


def full_symbol(exchange_code: str, symbol: str) -> str | None:
    row = next((e for e in EXCHANGES if e[0] == exchange_code), None)
    if row is None or symbol not in row[4]:
        return None
    return f"{symbol}{row[3]}"


def snapshot() -> dict[str, Any]:
    regions: dict[str, list[dict[str, Any]]] = {}
    for code, name, region, suffix, symbols in EXCHANGES:
        regions.setdefault(region, []).append({
            "code": code, "name": name, "suffix": suffix or "(yok)",
            "symbols": list(symbols), "count": len(symbols),
        })
    return {
        "ok": True, "go": False, "verdict": "NO-GO", "live_allowed": False,
        "auto_run": False, "paper_only": True,
        "regions": [{"region": r, "exchanges": rows}
                    for r, rows in regions.items()],
        "exchange_count": len(EXCHANGES),
        "symbol_count": sum(len(e[4]) for e in EXCHANGES),
        "source": "Yahoo Finance (yfinance) — ücretsiz, API anahtarı YOK",
        "reason": ("pazar verisi salt okunur; maliyet sonrası NET kanıtı ve "
                   "walk-forward doğrulaması yoksa NO-GO korunur, emir YOK"),
    }


def validate() -> dict[str, Any]:
    """Sembol listesinin yapısal temizliği (salt okunur, ağ çağrısı YOK)."""
    seen: set[str] = set()
    invalid: list[str] = []
    duplicates: list[str] = []
    checked = 0
    for code, name, region, suffix, symbols in EXCHANGES:
        if not (code and name and region):
            invalid.append(f"{code}:eksik_alan")
        for sym in symbols:
            checked += 1
            full = full_symbol(code, sym)
            if full is None or (suffix and not full.endswith(suffix)):
                invalid.append(f"{code}:{sym}:sonek")
            if full in seen:
                duplicates.append(str(full))
            seen.add(str(full))
    return {"ok": not invalid and not duplicates, "checked": checked,
            "unique": len(seen), "invalid": invalid, "duplicates": duplicates,
            "go": False, "verdict": "NO-GO", "live_allowed": False,
            "reason": ("Yahoo Finance sonekleriyle sembol haritası doğrulandı; "
                       "pazar verisi salt okunur, emir YOK")}


def fetch_safe(symbol: str, period: str = "5d") -> dict[str, Any]:
    """Ağ okumasını üstel geri çekilme ile yapar (ban/storm riskine karşı)."""
    from ui import data_freshness as fr

    def _call():
        r = fetch(symbol, period)
        if not r.get("ok"):
            raise RuntimeError(str(r.get("reason") or "veri_yok"))
        return r

    result = fr.fetch_retry(_call, attempts=3, base_delay=0.5)
    if not result["ok"]:
        return {"ok": False, "reason": result["reason"],
                "attempts": result["attempts"], "delays": result["delays"],
                "go": False, "verdict": "NO-GO", "live_allowed": False}
    return {**result["value"], "attempts": result["attempts"],
            "delays": result["delays"], "go": False, "verdict": "NO-GO",
            "live_allowed": False}


def fetch(symbol: str, period: str = "5d") -> dict[str, Any]:
    """İsteğe bağlı fiyat okuma — ağ varsa, fail-closed, emir YOK."""
    allowed = {full_symbol(e[0], s) for e in EXCHANGES for s in e[4]}
    if symbol not in allowed:
        return {"ok": False, "reason": "sembol_yok", "verdict": "NO-GO",
                "live_allowed": False}
    try:
        import yfinance as yf  # gecikmeli import — testler ağa çıkmaz

        data = yf.download(symbol, period=period, progress=False,
                           auto_adjust=False)
        if data is None or data.empty:
            return {"ok": False, "reason": "veri_yok", "verdict": "NO-GO",
                    "live_allowed": False}
        return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
                "symbol": symbol, "rows": len(data),
                "last_close": float(data["Close"].iloc[-1])}
    except Exception as exc:
        return {"ok": False, "reason": f"veri_alınamadı:{type(exc).__name__}",
                "verdict": "NO-GO", "live_allowed": False}
