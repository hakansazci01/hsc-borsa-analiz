"""VERGİ/LOT EXPORT — FIFO/LIFO/HIFO maliyet bazlı (P1).

İşlem listesinden cost basis hesaplar ve export formatı üretir.
Emir göndermez, yasal tavsiye değildir.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
"""

from __future__ import annotations

from typing import Any


def cost_basis(trades: list[dict[str, Any]], method: str = "FIFO") -> dict[str, Any]:
    m = str(method or "").upper()
    if m not in ("FIFO", "LIFO", "HIFO"):
        return {"ok": False, "reason": "gecersiz_metod", "live_allowed": False}
    buys: list[dict[str, Any]] = []
    realized: list[dict[str, Any]] = []
    for t in (trades or []):
        side = str(t.get("side", "")).upper()
        qty = float(t.get("qty", 0))
        price = float(t.get("price", 0))
        if side == "BUY":
            buys.append({"qty": qty, "price": price, "ts": t.get("ts")})
        elif side == "SELL":
            remaining = qty
            # metod seçimi
            if m == "FIFO":
                pool = buys
            elif m == "LIFO":
                pool = list(reversed(buys))
            else:  # HIFO: en yüksek maliyet önce
                pool = sorted(buys, key=lambda x: x["price"], reverse=True)
            for lot in pool:
                if remaining <= 0:
                    break
                if lot["qty"] <= 0:
                    continue
                take = min(remaining, lot["qty"])
                gain = (price - lot["price"]) * take
                realized.append({"qty": take, "buy_price": lot["price"],
                                "sell_price": price, "gain": round(gain, 6),
                                "method": m})
                lot["qty"] -= take
                remaining -= take
            # temizle
            buys = [b for b in buys if b["qty"] > 1e-12]
    total_gain = round(sum(r["gain"] for r in realized), 6)
    return {"ok": True, "method": m, "realized": realized,
            "total_gain": total_gain, "remaining_lots": buys,
            "live_allowed": False, "go": False}


def export_csv_rows(result: dict[str, Any]) -> list[str]:
    rows = ["qty,buy_price,sell_price,gain,method"]
    for r in (result.get("realized") or []):
        rows.append(f"{r['qty']},{r['buy_price']},{r['sell_price']},{r['gain']},{r['method']}")
    return rows


__all__ = ["cost_basis", "export_csv_rows"]
