"""POZİSYON TEZİ ARŞİVİ — neden açıldı, ne geçersiz kılardı, nasıl kapandı.

Güvenli otonom ajan mimarisinde broker "ne var", dosyalar "neden var"
kaynağıdır. Bu modül kâğıt işlemlerin tezini append-only JSONL'e yazar;
sır/bakiye/emir no içermez. Kapıyı açmaz, emir göndermez.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any

from ui import state_store

ROOT = pathlib.Path(__file__).resolve().parent.parent
THESES = ROOT / "users" / "position_thesis.jsonl"


def _ekle(row: dict[str, Any]) -> dict[str, Any]:
    p = pathlib.Path(THESES)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {"ts": time.time(), "zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), **row}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return payload


def ac(
    symbol: str, *, side: str = "AL", price: float, strategy: str,
    thesis: str, invalidation: str, user: str = "paper",
) -> dict[str, Any]:
    return _ekle({
        "olay": "AC",
        "symbol": str(symbol or "").upper(),
        "side": str(side or "AL").upper(),
        "price": float(price or 0),
        "strategy": str(strategy or ""),
        "tez": str(thesis or "")[:400],
        "gecersizleştirme": str(invalidation or "")[:400],
        "user": str(user or "paper"),
        "paper_only": True,
        "live_allowed": False,
    })


def kapat(
    symbol: str, *, exit_price: float, reason: str, net_pct: float,
    strategy: str = "",
) -> dict[str, Any]:
    return _ekle({
        "olay": "KAPAT",
        "symbol": str(symbol or "").upper(),
        "exit_price": float(exit_price or 0),
        "reason": str(reason or "")[:240],
        "net_pct": round(float(net_pct or 0), 6),
        "strategy": str(strategy or ""),
        "paper_only": True,
        "live_allowed": False,
    })


def son(kac: int = 20) -> list[dict[str, Any]]:
    try:
        rows = [json.loads(x) for x in pathlib.Path(THESES).read_text(
            encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return []
    return [r for r in rows if isinstance(r, dict)][-max(1, int(kac)):]


def snapshot(kac: int = 10) -> dict[str, Any]:
    return {
        "ok": True,
        "son_tezler": son(kac),
        "dosya": str(pathlib.Path(THESES).name),
        "paper_only": True,
        "live_allowed": False,
        "verdict": "NO-GO",
        "not": "tez arşivi kanıttır; emir veya getiri iddiası değildir",
    }
