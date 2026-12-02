# -*- coding: utf-8 -*-
"""::DEV — GERÇEK komisyon ölçümü + churn (sat→hemen-al) koruması.

Kaynak: Binance TR /open/v1/account/spot alanındaki
``fiatMakerCommission`` / ``fiatTakerCommission`` (TRY çiftleri için ölçülen
gerçek oranlar). Global spot maker=taker varsayımı TRY için yanlıştır.

Bu modül yalnızca okur/kaydeder; emir GÖNDERMEZ, sermaye sınırı KOYMAZ.
Churn koruması bir kenar (edge) filtresidir: aynı sembol stop ile satıldıktan
sonra olasılık komisyonu karşılayacak kadar artmadıysa geri alınmaz.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "son_satis.json"
COOLDOWN_SEC = 1800.0     # 30 dk — aynı coin'in 5 dk'lık döngüde geri alınmasını önler
MIN_PROB_IMPROVE = 0.02   # olasılık %2 puan artışı ≥ tur komisyonunu karşılar

_CACHE: dict[str, Any] = {"at": 0.0, "data": None}
_TTL = 300.0


def live_fees() -> dict[str, Any]:
    """Binance TR'den GERÇEK maker/taker komisyonunu oku (5 dk önbellek)."""
    now = time.time()
    cached = _CACHE.get("data")
    if cached is not None and now - float(_CACHE.get("at", 0)) < _TTL:
        return cached
    out: dict[str, Any] = {"ok": False, "maker_pct": 0.001, "taker_pct": 0.002,
                           "source": "varsayılan (canlı okunamadı)"}
    try:
        from ui import binance_tr_bot as _tr

        ok, data = _tr._request("/open/v1/account/spot", signed=True)
        if ok and isinstance(data, dict) and data.get("code") in (0, None):
            d = data.get("data") or {}
            taker = float(d.get("fiatTakerCommission") or d.get("takerCommission") or 0)
            maker = float(d.get("fiatMakerCommission") or d.get("makerCommission") or 0)
            if taker > 0 and maker > 0:
                out = {"ok": True, "maker_pct": maker, "taker_pct": taker,
                       "source": "Binance TR canlı /open/v1/account/spot"}
    except Exception as exc:
        out["reason"] = f"{type(exc).__name__}: {str(exc)[:100]}"
    _CACHE["at"] = now
    _CACHE["data"] = out
    return out


def round_trip_taker_pct() -> float:
    """Al+sat turunda ödenen gerçek komisyon (kesir)."""
    return round(2.0 * float(live_fees()["taker_pct"]), 8)


def _rows() -> dict[str, Any]:
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def record_sell(symbol: str, probability: float) -> None:
    d = _rows()
    d[str(symbol)] = {"ts": time.time(), "p": float(probability)}
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(d, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    except OSError:
        pass


def can_buy(symbol: str, probability: float) -> tuple[bool, str]:
    """Aynı sembol yakın zamanda stop ile satıldıysa geri alımı filtrele."""
    row = _rows().get(str(symbol))
    if not isinstance(row, dict):
        return True, ""
    age = time.time() - float(row.get("ts", 0))
    if age > COOLDOWN_SEC:
        return True, ""
    eski = float(row.get("p", 0))
    if float(probability) >= eski + MIN_PROB_IMPROVE:
        return True, f"olasılık {eski:.3f}→{float(probability):.3f} (komisyon karşılandı)"
    return False, (f"{symbol} {int(age)} sn önce satıldı (p={eski:.3f}); "
                   f"geri alım için p≥{eski + MIN_PROB_IMPROVE:.3f} gerekli")


def reset() -> None:
    STATE.unlink(missing_ok=True)
    _CACHE["data"] = None
