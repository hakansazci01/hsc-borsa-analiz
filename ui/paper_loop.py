# -*- coding: utf-8 -*-
"""PAPER FORWARD DÖNGÜ — gecikmeli veriyle gerçek zamanlı karar GÖZLEMI.

Meta ::HATIRLAT7: 19 kontrol backtest; gerçek zamanlı (gecikmeli veriyle)
paper döngü olmadan NO-GO yalnızca geçmişe bakıyor.

Bu modül mevcut ``ui/paper_forward.py`` append-only defterine **karar gözlemi**
yazar; EMİR GÖNDERMEZ. Her adım yalnızca o ana kadar gelmiş barları kullanır
(causal). Edge kanıtı yalnızca tamamlanmış NET paper işlemlerinden gelir.

HARD RULES: emir YOK, ağ YOK (mevcut tr_candles veri katmanı dışında),
canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ui import auth, paper_forward as pf

OBS_FILENAME = "paper_observations.jsonl"
OBS_PATH: Path | None = None
ALLOWED = ("AL", "SAT", "BEKLE")


def _path() -> Path:
    return Path(OBS_PATH) if OBS_PATH is not None else Path(auth.USERS_DIR) / OBS_FILENAME


def decision(close: Any, *, lookback: int = 12, min_move_bps: float = 25.0) -> dict[str, Any]:
    """Causal karar: son `lookback` barın getirisi eşikten fazlaysa yön, else BEKLE."""
    c = [float(x) for x in ([] if close is None else close) if isinstance(x, (int, float)) and x > 0]
    n = int(lookback)
    if len(c) < n + 1 or n < 2:
        return {"ok": False, "reason": "paper_karar:veri_yok", "live_allowed": False}
    move = (c[-1] / c[-1 - n] - 1.0) * 10000.0
    action = "AL" if move > min_move_bps else ("SAT" if move < -min_move_bps else "BEKLE")
    return {"ok": True, "action": action, "move_bps": round(move, 4),
            "lookback": n, "note": "yalnızca geçmiş barlar; emir yok",
            "live_allowed": False}


def observe(symbol: str, timeframe: str, close: Any, *,
            path: str | Path | None = None) -> dict[str, Any]:
    """Tek forward adımı: karar üret, append-only gözlem yaz."""
    d = decision(close)
    if not d["ok"]:
        return d
    p = Path(path) if path is not None else _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ts": time.time(), "symbol": str(symbol), "timeframe": str(timeframe),
           "action": d["action"], "move_bps": d["move_bps"],
           "paper_only": True, "order_placed": False, "live_allowed": False}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "record": rec, "live_allowed": False}


def read_observations(path: str | Path | None = None) -> list[dict[str, Any]]:
    p = Path(path) if path is not None else _path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and obj.get("paper_only") is True:
            out.append(obj)
    return out


def forward_audit(observations: Any = None, paper_path: str | Path | None = None) -> dict[str, Any]:
    """Gözlem sayısı + tamamlanmış NET paper işlem kanıtı → fail-closed karar."""
    obs = list(observations if observations is not None else read_observations())
    edge = pf.edge_ready(paper_path)
    decisions = {}
    for o in obs:
        a = str(o.get("action", "BEKLE"))
        decisions[a] = decisions.get(a, 0) + 1
    go = bool(edge.get("go")) and len(obs) >= 30
    return {"ok": True, "go": go, "verdict": "NO-GO" if not go else "GO-adayı",
            "observations": len(obs), "decisions": decisions,
            "edge_ready": bool(edge.get("go")),
            "reason": ("paper gözlemleri karar üretmez; GO yalnızca tamamlanmış "
                       "NET işlemlerinin 4 kapıdan geçmesiyle olur"),
            "live_allowed": False}


def run_live_step(symbol: str = "BTC_TRY", timeframe: str = "4h") -> dict[str, Any]:
    """Akış için tek canlı-adım: gecikmeli veriyi çek → gözlem yaz → denetle."""
    from ui import tr_candles
    try:
        f = tr_candles.fetch(symbol, timeframe, 200)
    except Exception as exc:
        return {"ok": False, "reason": f"paper_adim:{type(exc).__name__}",
                "live_allowed": False}
    if f is None or getattr(f, "empty", True):
        return {"ok": False, "reason": "paper_adim:veri_yok", "live_allowed": False}
    o = observe(symbol, timeframe, f["Close"].tolist())
    if not o["ok"]:
        return o
    a = forward_audit()
    return {"ok": True, "action": o["record"]["action"],
            "move_bps": o["record"]["move_bps"], "verdict": a["verdict"],
            "observations": a["observations"], "live_allowed": False}
