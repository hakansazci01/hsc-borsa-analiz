"""::DEV — MAKER EMİR + TTL İPTAL (komisyonu yarıya indirir).

Ölçüm: tüm gerçek dolumlar TAKER (%0.2). Binance TR maker %0.1.
Maker emir, piyasayı kovalamadan deftere yerleşir; belirli süre dolmazsa
iptal edilir (md §3.4). Yalnızca emir parametrelerini yönetir, karar vermez.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "bekleyen_emirler.json"
TTL_SEC = 300.0     # 5 dk — dolmazsa iptal, sermaye kilitli kalmasın
OFFSET_PCT = 0.0     # 1 tick — en agresif maker fiyatı, hızlı eşleşir


def fiyat(sembol: str, side: str, live_px: float) -> float:
    """Maker fiyatı: AL için altında, SAT için üstünde (hemen eşleşmez)."""
    px = float(live_px)
    if px <= 0:
        return 0.0
    from ui import tr_scalper as _ts

    tick = float(_ts._filters(sembol).get("tick") or 0) or px * 0.0001
    offset = max(tick, px * OFFSET_PCT)  # OFFSET_PCT=0 → tam 1 tick
    return round((px - offset) if side == "BUY" else (px + offset), 8)


def _yukle() -> dict[str, Any]:
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _kaydet(d: dict[str, Any]) -> None:
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(d, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    except OSError:
        pass


def izin(sembol: str) -> bool:
    """Aynı sembolde bekleyen maker emir varsa yeni emir açılmaz."""
    row = _yukle().get(str(sembol))
    return not (isinstance(row, dict) and row.get("order_id"))


def kaydet(sembol: str, order_id: Any, *, user: str = "", qty: float = 0.0,
           price: float = 0.0) -> None:
    if not order_id:
        return
    d = _yukle()
    d[str(sembol)] = {"order_id": str(order_id), "ts": time.time(),
                      "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                      "user": user, "qty": float(qty), "price": float(price)}
    _kaydet(d)


def sync_fills() -> list[str]:
    """Bekleyen maker emirleri sorgula; dolanı pozisyon/kotaya işle, iptali sil."""
    dolan: list[str] = []
    for sembol, row in list(_yukle().items()):
        if not isinstance(row, dict) or not row.get("order_id"):
            continue
        try:
            from ui import binance_tr_bot as _bt
            from ui import kullanici_emir as _ke
            from ui import order_gateway as _gw

            _ok, data = _bt._request(_gw.DETAIL_PATH,
                                    {"orderId": row["order_id"]}, signed=True)
            body = ((data.get("data") or {})
                     if isinstance(data, dict) and data.get("code") in (0, None)
                     else {})
            filled_qty = float(body.get("executedQty") or 0)
            status = str(body.get("status") or "")
            if filled_qty > 0:
                px = float(body.get("executedPrice") or row.get("price") or 0)
                _ke.confirm_fill(str(row.get("user") or "hakancabuk"),
                                 sembol, filled_qty, px)
                dolan.append(f"{sembol} ({filled_qty:.6f} @ {px:.2f})")
            elif status in ("3", "CANCELED", "5", "REJECTED", "6", "EXPIRED"):
                pass  # TTL temizliği halle eder; yine de kaldır
            else:
                continue
            temizle(sembol)
        except Exception:
            continue
    return dolan


def temizle(sembol: str) -> None:
    d = _yukle()
    if str(sembol) in d:
        del d[str(sembol)]
        _kaydet(d)


def suresi_gecenleri_iptal_et() -> list[str]:
    """TTL dolan maker emirleri iptal et; boş yuvaları serbest bırak."""
    iptal = []
    for sembol, row in list(_yukle().items()):
        if not isinstance(row, dict):
            continue
        if time.time() - float(row.get("ts", 0)) < TTL_SEC:
            continue
        try:
            from ui import tr_scalper as _ts

            r = _ts.cancel_order(order_id=row.get("order_id"))
            if r.get("ok"):
                iptal.append(sembol)
        except Exception:
            continue
        temizle(sembol)
    # Kayıt dışı kalmış (eski sürümden) borsa emirleri de temizlenir.
    try:
        from ui import binance_tr_bot as _bt
        from ui import kullanici_emir as _ke
        from ui import order_gate as _gate
        from ui import order_gateway as _gw

        ok, data = _bt._request(_gw.OPEN_ORDERS_PATH, signed=True)
        rows = (((data.get("data") or {}).get("list") or [])
                if (ok and isinstance(data, dict) and data.get("code") in (0, None))
                else [])
        for o in rows:
            sym = str(o.get("symbol") or "").upper()
            if sym not in _ke.OTONOM_SEMBOLLER:
                continue
            try:
                yas = time.time() - float(o.get("createTime") or 0) / 1000.0
            except (TypeError, ValueError):
                continue
            if yas < TTL_SEC:
                continue
            try:
                _gate.arm_user_order(
                    symbol=sym,
                    side="BUY" if str(o.get("side")) in ("0", "1") else "SELL",
                    qty=float(o.get("origQty") or 0) or 1e-9,
                    notional_try=max(1.0, float(o.get("origQuoteQty") or 1)),
                    phrase_ok=True, ack_ok=True)
                from ui import tr_scalper as _ts2

                r = _ts2.cancel_order(order_id=o.get("orderId"))
                if r.get("ok"):
                    iptal.append(f"borsa:{sym}")
            except Exception:
                continue
    except Exception:
        pass
    return iptal
