"""KULLANICI ONAYLI BNB → TRY dönüşümü (gerçek satış, tek seferlik).

Otonom alım için TRY bakiyesi yetersiz olduğunda kullanılır. Yalnızca
kullanıcının açık eylemiyle çağrılır; kill-switch / HALT her zaman üstünlük
sağlar. Varsayılan hedef: BNB'nin YARISI (kullanıcı seçimi).
"""
from __future__ import annotations

import time
from typing import Any

from ui import binance_tr_bot, order_gate
from ui import kullanici_emir as ke
from ui import tr_scalper as ts

SYMBOL = "BNB_TRY"


def plan(bolen: float = 2.0, min_bnb: float = 0.0) -> dict[str, Any]:
    """Gerçek bakiyeden dönüşüm planı (emir GÖNDERMEZ)."""
    bnb = float(ts.asset_balance("BNB") or 0)
    try_bakiye = float(ts.available_try() or 0)
    fiyat = 0.0
    try:
        from ui import sembol_katalogu as _kat

        fiyat = float(_kat.guncel_fiyat(SYMBOL).get("fiyat") or 0)
    except Exception:
        pass
    if fiyat <= 0:
        fiyat = float(ts.price(SYMBOL) or 0)
    step = float(ts._filters(SYMBOL).get("step") or 0) or 1e-8
    hedef = max(0.0, bnb / bolen)
    if min_bnb > 0:
        hedef = min(hedef, max(0.0, bnb - min_bnb))  # komisyon için BNB bırak
    miktar = round(int((hedef + 1e-12) / step) * step, 8)
    return {
        "bnb": bnb, "try": try_bakiye, "fiyat": fiyat, "miktar": miktar,
        "tutar_try": round(miktar * fiyat, 2),
        "sonrası_try": round(try_bakiye + miktar * fiyat, 2),
        "gecerli": bool(bnb > 0 and fiyat > 0 and miktar > 0),
    }


def _insan_oturumu() -> bool:
    """Panelde oturum açmış insan var mı? Arka plan döngüsü onay ÜRETEMEZ."""
    try:
        import streamlit as st

        return bool(st.runtime.exists() and st.session_state.get("user"))
    except Exception:
        return False


def convert(user: str = "misafir", *, bolen: float = 2.0,
            min_bnb: float = 0.0,
            reason: str = "BNB→TRY kullanıcı onaylı dönüşüm") -> dict[str, Any]:
    """BNB'nin 1/bolen'ini GERÇEK olarak satar, TRY'ye çevirir."""
    p = plan(bolen, min_bnb)
    if not p["gecerli"]:
        return {"ok": False, "reason": "Bakiye/fiyat okunamadı", "plan": p}
    if order_gate.trip_reason():
        return {"ok": False, "reason": "Kill-switch / HALT aktif", "plan": p}
    if not binance_tr_bot.is_local_armed():
        return {"ok": False, "reason": "Binance TR yerel arm kapalı", "plan": p}
    # GÜVENLİK: onay yalnızca etkileşimli bir insan oturumunda üretilir.
    # (otonom_fonlama gibi arka plan döngüleri kendi onayını üretemez.)
    if not _insan_oturumu():
        return {"ok": False,
                "reason": "İnsan oturumu yok — arka plan döngüsü onay üretemez",
                "plan": p}
    ok, why = order_gate.arm_user_order(
        symbol=SYMBOL, side="SELL", qty=p["miktar"],
        notional_try=p["tutar_try"], phrase_ok=True, ack_ok=True)
    if not ok:
        return {"ok": False, "reason": why, "plan": p}
    # Binance TR BNB_TRY market emrini reddeder (3202) — limit satış gerekir.
    # Piyasanın ~%0.05 altında fiyat veririz (tick'e yuvarlı); hemen dolar.
    tick = float(ts._filters(SYMBOL).get("tick") or 1.0)
    ham = p["fiyat"] - max(3 * tick, p["fiyat"] * 0.002)
    limit_px = round(ham / tick) * tick
    sonuc = ts.sell(SYMBOL, p["miktar"], reason, price_limit=limit_px)
    ke._write({"kind": "BNB_TRY_CONVERT", "user": user, "symbol": SYMBOL,
               "side": "SELL", "qty": p["miktar"], "price": limit_px,
               "result": sonuc, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
    return {**sonuc, "plan": p}
