"""GÜVENLİK KATMANLARI — strateji değil, sadece fren ve izleme.

1) Stale-data: son tick yaşı >60 sn → ALIM YOK; >120 sn → SATIM da bekletilir.
2) Slippage CUSUM: beklenen %0,05 sapma biriktirilir; >%0,30 uyarı, >%0,50 alım durur.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import auth, state_store

STALE_BUY_SEC = 60
STALE_SELL_SEC = 120
EXPECTED_SLIPPAGE_PCT = 0.05
CUSUM_ALERT = 0.30
CUSUM_HALT = 0.50
STATE = auth.USERS_DIR / "safety_guards.json"


def _load() -> dict[str, Any]:
    d = state_store.read_json(STATE, default={})
    return d if isinstance(d, dict) else {}


def _save(d: dict[str, Any]) -> None:
    # Bölüm 11: fren state'i atomik — yarım yazımda fren kaybolmasın.
    state_store.atomic_write_json(STATE, d)


# ---------------------------------------------------------- 1) STALE DATA
def tick_age() -> int:
    """WS ve REST kaynaklarından EN TAZE olanın yaşı (saniye)."""
    from ui import live_feed, ws_feed

    ages: list[int] = []
    try:
        ws = ws_feed.status()
        if ws.get("connected") and ws.get("age") is not None:
            ages.append(int(ws["age"]))
    except Exception:
        pass
    try:
        fs = live_feed.status()
        if fs.get("price_age") is not None:
            ages.append(int(fs["price_age"]))
    except Exception:
        pass
    return min(ages) if ages else 9999


def stale_check(sell: bool = False) -> tuple[bool, str]:
    """(izin var mı, mesaj). sell=True ise satım eşiği (%120 sn) uygulanır."""
    age = tick_age()
    limit = STALE_SELL_SEC if sell else STALE_BUY_SEC
    if age > limit:
        if sell:
            return False, f"STALE: fiyat {age} sn bayat, satış bekletildi"
        return False, f"STALE: fiyat {age} sn bayat, alım atlandı"
    return True, f"Taze ({age} sn)"


# ------------------------------------------------------- 2) SLIPPAGE CUSUM
def record_slippage(actual_pct: float) -> dict[str, Any]:
    """Gerçek slippage yüzdesini kaydet, CUSUM'u güncelle."""
    st = _load()
    history = [float(x) for x in st.get("history", [])][-9:]
    history.append(float(actual_pct))
    deviation = float(actual_pct) - EXPECTED_SLIPPAGE_PCT
    cusum = max(0.0, float(st.get("cusum", 0.0) or 0) + deviation)
    st.update(history=history, cusum=round(cusum, 4),
              last_dev=round(deviation, 4),
              at=time.strftime("%Y-%m-%d %H:%M:%S"))
    _save(st)
    s = status()
    if s["halt"]:
        state_store.audit("HALT", {"source": "safety_guards",
                                   "reason": "slippage CUSUM alarm"})
    elif s["state"] == "UYARI":
        state_store.audit("BRAKE", {"source": "safety_guards",
                                    "reason": "slippage CUSUM uyarısı"})
    return s


def status() -> dict[str, Any]:
    st = _load()
    cusum = float(st.get("cusum", 0.0) or 0)
    hist = [float(x) for x in st.get("history", [])]
    recent5 = round(sum(hist[-5:]) / len(hist[-5:]), 3) if hist else 0.0
    state = "Normal"
    msg = ""
    if cusum > CUSUM_HALT:
        state = "ALARM"
        msg = (f"SLIPPAGE ALARM: CUSUM %{cusum:.2f}, alım durduruldu "
               f"— son 5 işlem ort. %{recent5:.2f}")
    elif cusum > CUSUM_ALERT:
        state = "UYARI"
        msg = (f"SLIPPAGE UYARISI: Modelden sapma %{cusum:.2f}, "
               f"son 5 işlem ort. %{recent5:.2f}")
    return {
        "cusum_pct": round(cusum, 3),
        "state": state,
        "msg": msg,
        "recent5_avg_pct": recent5,
        "halt": cusum > CUSUM_HALT,
        "expected_pct": EXPECTED_SLIPPAGE_PCT,
        "at": st.get("at", "—"),
    }


def buy_allowed() -> tuple[bool, str]:
    s = status()
    return (not s["halt"]), s["msg"]


# ------------------------------------------- 3) SON 10 İŞLEM WIN RATE FRENİ
WIN_RATE_WINDOW = 10
WIN_RATE_MIN_PCT = 30.0


def recent_trade_stats(window: int = WIN_RATE_WINDOW) -> dict[str, Any]:
    """trades.csv'den son N kapamış işlemin gerçek win rate'i.

    Sembol '—' olan satırlar slippage kaydıdır, işlem sayılmaz.
    """
    import csv as _csv

    from ui import tr_scalper as t

    rows: list[dict[str, Any]] = []
    if t.TRADES_CSV.exists():
        try:
            with t.TRADES_CSV.open(encoding="utf-8-sig", newline="") as fh:
                rows = list(_csv.DictReader(fh))
        except Exception:
            rows = []
    closed = [r for r in rows if str(r.get("sembol", "")).strip() not in ("", "—")]
    recent = closed[-window:]
    pnls = [float(r.get("net_kar_zarar", 0) or 0) for r in recent]
    wins = sum(1 for x in pnls if x > 0)
    rate = round(wins / len(pnls) * 100, 1) if pnls else 0.0
    return {"trades": len(pnls), "wins": wins, "losses": len(pnls) - wins,
            "win_rate": rate, "window": window}


def win_rate_allowed() -> tuple[bool, str]:
    """Son 10 işlemde win rate <%30 ise yeni alım DUR (log + panel)."""
    s = recent_trade_stats()
    if s["trades"] >= WIN_RATE_WINDOW and s["win_rate"] < WIN_RATE_MIN_PCT:
        state_store.audit("BRAKE", {"source": "safety_guards",
                                    "reason": "win rate freni"})
        return False, (f"WIN RATE FRENİ: son {s['trades']} işlemde %{s['win_rate']:.0f} "
                       f"< %{WIN_RATE_MIN_PCT:.0f} — yeni alım durduruldu")
    return True, ""
