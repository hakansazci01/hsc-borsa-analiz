"""EMİR PROVASI — gerçek borsa fiyatı ve filtreleriyle emir gövdessini doğrular.

Bu modül **asla emir göndermez**. Amacı: canlı Binance TR kotasyonu,
LOT_SIZE / PRICE_FILTER / NOTIONAL filtreleri ve hesap bakiyesiyle bir emrin
gönderilebilir olup olmadığını göstermek; kapı kapalıyken bile gerçek emir
yolunun çalışır durumda olduğunu kanıtlamak.

`ui.order_gateway.submit` yalnızca merkezi kapı GO ise çağrılır; burada
çağrılmaz. `live_allowed` her zaman False, `sent` her zaman False.
"""
from __future__ import annotations

from typing import Any, Callable

SYMBOL = "BTC_TRY"


def _f(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and x not in (float("inf"), float("-inf")) else None


def _yuvarla(v: float, adim: float | None, *, asagi: bool = True) -> float:
    if not adim or adim <= 0:
        return v
    import math
    from decimal import Decimal

    ondalik = max(0, -Decimal(str(adim)).normalize().as_tuple().exponent)
    if asagi:
        return round(math.floor(v / adim + 1e-12) * adim, ondalik)
    return round(round(v / adim) * adim, ondalik)


def rehearse(
    symbol: str = SYMBOL,
    side: str = "BUY",
    notional_try: float = 100.0,
    *,
    post_only: bool = False,
    algo: str = "",
    price_getter: Callable[[str], Any] | None = None,
    filters_getter: Callable[[str], dict[str, float]] | None = None,
    balance_getter: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    """Emri kurar ve filtreleri doğrular; göndermez."""
    sym = str(symbol or SYMBOL).upper()
    taraf = str(side or "BUY").upper()
    nedenler: list[str] = []

    fiyat = None
    try:
        fiyat = _f((price_getter or _fiyat)(sym))
    except Exception as exc:
        nedenler.append(f"fiyat alınamadı: {type(exc).__name__}")
    if fiyat is None or fiyat <= 0:
        nedenler.append("geçerli canlı fiyat yok")

    filtreler: dict[str, float] = {}
    try:
        filtreler = (filters_getter or _filtreler)(sym) or {}
    except Exception as exc:
        nedenler.append(f"filtreler alınamadı: {type(exc).__name__}")
    tick = _f(filtreler.get("tick")) or 0.0
    step = _f(filtreler.get("step")) or 0.0
    min_qty = _f(filtreler.get("min_qty")) or 0.0
    min_notional = _f(filtreler.get("min_notional")) or 10.0

    istenen = _f(notional_try) or 0.0
    if istenen <= 0:
        nedenler.append("notional sıfır veya negatif")

    fiyat_tick = _yuvarla(fiyat or 0.0, tick, asagi=False) if fiyat else 0.0
    # MAKER (post-only): alışta en iyi alışın altına, satışta en iyi satışın
    # üstüne fiyat koy ki emir karşı tarafı kesmesin (taker olmasın).
    maker_fiyat = None
    if post_only and fiyat_tick > 0 and tick > 0:
        if taraf == "BUY":
            maker_fiyat = _yuvarla(fiyat_tick - tick, tick)
        else:
            maker_fiyat = _yuvarla(fiyat_tick + tick, tick, asagi=False)
        if maker_fiyat <= 0:
            nedenler.append("maker fiyatı geçersiz (tick altı)")
    emir_fiyat = maker_fiyat or fiyat_tick
    miktar = _yuvarla(istenen / fiyat, step) if fiyat and fiyat > 0 and istenen > 0 else 0.0
    gercek_notional = miktar * (emir_fiyat or fiyat or 0.0)

    if fiyat and tick > 0 and abs(fiyat - fiyat_tick) > tick * 0.51:
        nedenler.append("fiyat tick'e yuvarlanamadı")
    if miktar <= 0:
        nedenler.append("miktar hesaplanamadı")
    if min_qty > 0 and miktar < min_qty:
        nedenler.append(f"miktar {miktar:.8f} < minQty {min_qty:.8f}")
    if gercek_notional < min_notional:
        nedenler.append(
            f"notional ₺{gercek_notional:.2f} < minNotional ₺{min_notional:.2f}"
        )

    bakiye = None
    if taraf == "BUY":
        try:
            bakiye = _f((balance_getter or _bakiye)())
        except Exception as exc:
            nedenler.append(f"bakiye okunamadı: {type(exc).__name__}")
        if bakiye is not None and gercek_notional > bakiye:
            nedenler.append(f"bakiye yetersiz: ₺{bakiye:.2f} < ₺{gercek_notional:.2f}")
    elif taraf != "SELL":
        nedenler.append("geçersiz taraf (BUY/SELL olmalı)")

    hazir = not nedenler
    plan: dict[str, Any] | None = None
    if str(algo or "").strip():
        from ui import execution_algo as _ea

        plan = _ea.plan(algo, gercek_notional or istenen,
                        price=emir_fiyat or fiyat or 0.0,
                        slices=5, duration_min=30.0,
                        visible_try=max(min_notional,
                                        (gercek_notional or istenen) / 4.0),
                        min_notional=min_notional, step=step)
        if not plan.get("ok"):
            nedenler.append("icra planı: " + str(plan.get("reason")))
    return {
        "ok": True,
        "symbol": sym,
        "side": taraf,
        "price": fiyat,
        "price_tick": emir_fiyat or None,
        "maker_price": maker_fiyat,
        "post_only": bool(post_only),
        "order_type": 7 if post_only else (1 if fiyat else 2),
        "tick": tick or None,
        "step": step or None,
        "requested_notional_try": istenen,
        "quantity": miktar or None,
        "actual_notional_try": round(gercek_notional, 4),
        "min_qty": min_qty or None,
        "min_notional_try": min_notional,
        "balance_try": bakiye,
        "hazir": hazir,
        "execution_plan": plan,
        "nedenler": nedenler,
        "sent": False,
        "live_allowed": False,
        "paper_only": True,
        "verdict": "NO-GO",
        "not": "emir provasıdır; gönderim yapılmaz, merkezi kapıyı açmaz",
    }


def _fiyat(sym: str) -> Any:
    from ui import tr_book

    px = tr_book.mid(sym)
    if px:
        return px
    from ui import tr_scalper

    return tr_scalper.price(sym)


def _filtreler(sym: str) -> dict[str, float]:
    from ui import tr_scalper

    return tr_scalper._filters(sym)


def _bakiye() -> Any:
    from ui import tr_scalper

    return tr_scalper.available_try()
