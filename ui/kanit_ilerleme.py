"""HEDEFE İLERLEME — kanıt eşiklerine yakınlık, gerçek veriden.

Bar süs değildir: her değer `users/edge_verdict.json` (kanıt dosyası) ve
`ui.order_gate.EDGE_THRESHOLDS` (tek eşik kaynağı) üzerinden hesaplanır.
Dosya yoksa/bozuksa bar 0'dır ve bunu açıkça söyler (fail-closed).
Kapı GO ise toplam %100'dür.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any

from ui import order_gate

ROOT = pathlib.Path(__file__).resolve().parent.parent
EDGE = ROOT / "users" / "edge_verdict.json"


def _f(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and x not in (float("inf"), float("-inf")) else None


def _sinir(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _oku() -> dict[str, Any]:
    try:
        data = json.loads(EDGE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def hesapla(veri: dict[str, Any] | None = None) -> dict[str, Any]:
    """Kanıt verisinden ilerleme tablosu (saf fonksiyon, test edilebilir)."""
    d = veri if isinstance(veri, dict) else {}
    e = dict(getattr(order_gate, "EDGE_THRESHOLDS", {}) or {})
    dsr_min = float(e.get("dsr_min", 0.95))
    pbo_max = float(e.get("pbo_max", 0.10))
    oos_min = float(e.get("oos_expectancy_min", 0.0))
    min_trades = float(e.get("min_trades", 30))
    dd_max = float(e.get("max_drawdown_pct", 20.0))

    rows: list[dict[str, Any]] = []

    def ekle(ad: str, deger: Any, esik: Any, yuzde: float, gecti: bool,
             iyi: str = "yuksek") -> None:
        rows.append({"ad": ad, "deger": deger, "esik": esik,
                     "yuzde": round(_sinir(yuzde), 4), "gecti": bool(gecti),
                     "iyi": iyi})

    dsr = _f(d.get("dsr"))
    ekle("DSR (aşırı uyum düzeltmesi)", dsr, dsr_min,
         (dsr / dsr_min) if dsr is not None else 0.0,
         dsr is not None and dsr >= dsr_min)
    pbo = _f(d.get("pbo"))
    if pbo is None:
        pbo_y = 0.0
    elif pbo <= pbo_max:
        pbo_y = 1.0
    else:
        pbo_y = pbo_max / pbo
    ekle("PBO (backtest aşırı uyum olasılığı)", pbo, pbo_max, pbo_y,
         pbo is not None and pbo < pbo_max, iyi="dusuk")
    oos = _f(d.get("oos_expectancy"))
    ekle("OOS net beklenti", oos, oos_min,
         1.0 if oos is not None and oos > oos_min else 0.0,
         oos is not None and oos > oos_min)
    trades = _f(d.get("trades"))
    ekle("İşlem sayısı (örneklem)", trades, min_trades,
         (trades / min_trades) if trades is not None else 0.0,
         trades is not None and trades >= min_trades)
    dd = _f(d.get("max_drawdown_pct"))
    ekle("Maks drawdown", dd, dd_max,
         1.0 if dd is not None and abs(dd) <= dd_max else 0.0,
         dd is not None and abs(dd) <= dd_max, iyi="dusuk")
    paper = d.get("paper_go")
    ekle("Paper-forward kanıtı", paper, True, 1.0 if paper is True else 0.0,
         paper is True)

    toplam = sum(r["yuzde"] for r in rows) / len(rows) if rows else 0.0
    kapi_go = False
    try:
        kapi_go = bool(order_gate.status().get("go"))
    except Exception:
        kapi_go = False
    if kapi_go:
        toplam = 1.0
    return {
        "yuzde": round(_sinir(toplam), 4),
        "yuzde100": int(round(_sinir(toplam) * 100)),
        "kriterler": rows,
        "kapi_go": kapi_go,
        "verdict": "NO-GO",
        "live_allowed": False,
        "kaynak": EDGE.name,
        "guncelleme": (time.strftime(
            "%Y-%m-%dT%H:%M:%S", time.localtime(EDGE.stat().st_mtime))
            if EDGE.exists() else None),
        "not": "bar kanıt eşiklerine yakınlıktır; emir yetkisi veya tavsiye değildir",
    }


def ilerleme() -> dict[str, Any]:
    """Canlı ilerleme (dosya okur + kapı durumu). Ağ isteği YOK."""
    return hesapla(_oku())
