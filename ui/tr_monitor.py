"""
Binance TR canlı izleme katmanı.

Gerçek zamanlı olarak şunları tutar:
- Ne alındı / hangi fiyattan / kaç adet / kaç TL
- Anlık fiyat, anlık Kar/Zarar (TL ve yüzde)
- Geçen süre (saniye), TP/SL'a kalan mesafe
- Yazılan komisyon, gerçekleşen Kar/Zarar, işlem sayısı, kazanma oranı
- Her 15 saniyede bir fiyat anlık görüntüsü (JSONL) — grafik için

Veriler ui.tr_scalper'in yerel durum dosyasından ve gerçek borsa API'sinden gelir.
Hiçbir değer uydurulmaz; fiyat alınamazsa alan "—" olarak kalır.
"""

from __future__ import annotations

import json
import time
from typing import Any

from ui import auth

SNAPSHOTS = auth.USERS_DIR / "tr_scalper_snapshots.jsonl"
TAKER_FEE = 0.001  # Binance TR piyasa emri komisyonu (taker)


def append_snapshot(rec: dict[str, Any]) -> None:
    SNAPSHOTS.parent.mkdir(parents=True, exist_ok=True)
    with SNAPSHOTS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def recent_snapshots(limit: int = 180) -> list[dict[str, Any]]:
    if not SNAPSHOTS.exists():
        return []
    try:
        lines = SNAPSHOTS.read_text(encoding="utf-8").splitlines()
        out = []
        for line in lines[-limit:]:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out
    except OSError:
        return []


def _age(entry_ts: float | None) -> str:
    if not entry_ts:
        return "—"
    sec = max(0, int(time.time() - float(entry_ts)))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def legacy_state() -> dict[str, Any]:
    """Eski scalper state dosyası (silinmez — geçmiş burada)."""
    path = auth.USERS_DIR / "tr_scalper_state.json"
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def merged_history() -> list[dict[str, Any]]:
    """Yeni + eski state dosyalarındaki gerçek işlemleri birleştir (tekrar yok)."""
    from ui import tr_scalper as t

    rows = list(legacy_state().get("history", [])) + list(t._load().get("history", []))
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for h in rows:
        key = f"{h.get('symbol')}|{h.get('exit_time')}|{h.get('entry')}"
        if key in seen:
            continue
        seen.add(key)
        out.append(h)
    return out


def live_metrics() -> dict[str, Any]:
    """Anlık pozisyon + gerçek piyasa verisinden tüm metrikler."""
    from ui import tr_scalper as t

    st = t._load()
    pos = st.get("position")
    hist = merged_history()
    out: dict[str, Any] = {
        "history": hist,
        "realized_pnl": round(sum(float(h.get("net_pnl", h.get("pnl", 0))) for h in hist), 4),
        "fees_paid": round(float(st.get("fees_paid", 0) or 0) +
                           float(legacy_state().get("fees_paid", 0) or 0), 4),
        "position": None,
    }
    if not pos:
        return out

    sym = pos.get("symbol")
    entry = float(pos.get("entry", 0) or 0)
    qty = float(pos.get("qty", 0) or 0)
    px = t.price(sym)
    now = px if px else entry
    pnl = (now - entry) * qty
    pct = (now / entry - 1) * 100 if entry else 0.0
    tp = float(pos.get("tp", 0) or 0)
    sl = float(pos.get("sl", 0) or 0)
    span = (tp - sl) or 1
    progress = max(0.0, min(1.0, (now - sl) / span)) if tp and sl else 0.5
    out["position"] = {
        "symbol": sym,
        "qty": qty,
        "entry": entry,
        "cost": entry * qty,
        "entry_time": pos.get("time", "—"),
        "elapsed": _age(pos.get("entry_ts")),
        "price": px,
        "value": now * qty,
        "pnl": round(pnl, 4),
        "pct": round(pct, 3),
        "tp": tp,
        "sl": sl,
        "effective_sl": float(pos.get("effective_sl", sl) or sl),
        "peak": float(pos.get("peak", entry) or entry),
        "progress": round(progress, 3),
        "order_id": pos.get("order_id", "—"),
        "fee_est": round(entry * qty * TAKER_FEE, 4),
    }
    return out


def summary() -> dict[str, Any]:
    """Tüm işlemlerden istatistik — TEK kaynak: ``ui.pnl_source`` (P0-13).

    Panelin gösterdiği Kar/Zarar, işlem sayısı, komisyon ve kazanma oranı
    dolum defterinden (``users/tr_daily_state.json``) türetilir; aynı sayılar
    FastAPI ``/pnl`` ucu tarafından döndürülür. Kaynak okunamazsa sayı
    uydurulmaz: alanlar ``None`` ve ``reason`` dolu döner.
    """
    from ui import pnl_source

    snap = pnl_source.pnl_snapshot()
    seri = list(snap.get("detail", {}).get("net_pnl_series") or [])
    durations = [d for d in (snap.get("detail", {}).get("durations") or []) if d]
    if not snap.get("ok"):
        return {
            "trades": None, "wins": None, "losses": None,
            "win_rate": None, "net_pnl": None, "fees": None,
            "avg_seconds": None, "best": None, "worst": None,
            "veri": "yok", "reason": snap.get("reason", ""),
            "source": snap.get("source"), "snapshot": snap,
        }
    wins = [n for n in seri if n > 0]
    return {
        "trades": snap["trade_count"],
        "wins": len(wins),
        "losses": len(seri) - len(wins),
        "win_rate": round(len(wins) / len(seri) * 100, 1) if seri else 0.0,
        "net_pnl": snap["realized"],
        "fees": snap["fees"],
        "avg_seconds": round(sum(durations) / len(durations), 0) if durations else 0,
        "best": round(max(seri), 4) if seri else 0.0,
        "worst": round(min(seri), 4) if seri else 0.0,
        "veri": "var", "reason": snap.get("reason", ""),
        "source": snap.get("source"), "snapshot": snap,
    }
