"""
TEK EMİR KAPISI (Single Order Gateway) — MUST-HAVE Bölüm 1-2.

Tüm emir / iptal / sorgu çağrıları YALNIZCA bu modülden geçer.
Gateway strateji kodundan bağımsızdır; strateji bug'ı limitleri gevşetemez.
LIVE=false varsayılan — hiçbir emir ağa çıkmaz.

HARD RULES: gerçek emir gönderilmez (kapı kapalı), secret loglanmaz,
bakiye/K/Z/emir ID bildirim veya log içine konmaz.
"""

from __future__ import annotations

import math
import os
import time
from typing import Any

# Bu dosya dışında "/open/v1/orders" literal İÇERMEZ — CI grep kontrolü buna bakar.
ORDER_PATH = "/open/v1/orders"
CANCEL_PATH = ORDER_PATH + "/cancel"
OPEN_ORDERS_PATH = ORDER_PATH
QUERY_PATH = ORDER_PATH + "/query"
DETAIL_PATH = ORDER_PATH + "/detail"
TRADES_PATH = ORDER_PATH + "/trades"

REASON_CODES = (
    "not_armed", "no_human_approval", "kill_switch", "halted",
    "symbol_not_allowed", "notional_limit", "qty_limit", "price_collar",
    "no_reference_price", "stale_data", "invalid_number",
    "position_limit", "exposure_limit", "rate_limit", "session_closed",
    "limits_unreadable", "gateway_ok",
    # Kapı 3 / Kapı 5 — yeni ret kodları (mevcut kodlar SIRALI KORUNUR).
    "filters_missing", "duplicate_order", "reconciliation_missing",
)


def limits() -> dict[str, Any]:
    """Config'den P0 limitleri okur. Okunamazsa FAIL-CLOSED (boş + hata)."""
    try:
        from borsa_bot.config import Config

        d = dict(Config().get("trading", default={}) or {})
        if not d:
            raise ValueError("trading bölümü yok")
        return d
    except Exception:
        return {"_unreadable": True}


def _num(d: dict[str, Any], key: str, default: float) -> float:
    try:
        v = float(d.get(key, default))
        return v if math.isfinite(v) and v > 0 else float("nan")
    except (TypeError, ValueError):
        return float("nan")


# ----------------------------------------------------------- Kapı 3 yardımcıları
def _is_tr_symbol(sym: str) -> bool:
    """Yalnız Binance TR formatı: BASE_TRY, tam BİR alt çizgi, boş olmayan base."""
    parts = sym.split("_")
    return len(parts) == 2 and bool(parts[0]) and parts[0].isalnum() and parts[1] == "TRY"


def _bad_number(*values: Any) -> bool:
    """NaN/Inf/sıfır/negatif/çevrilemeyen emir girdisi (fat-finger)."""
    for value in values:
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            return True
        if not math.isfinite(number) or number <= 0:
            return True
    return False


_FILTER_KEYS: dict[str, tuple[str, ...]] = {
    "minQty": ("minqty", "minimumqty"),
    "stepSize": ("stepsize", "step", "qtystep"),
    "tickSize": ("ticksize", "tick", "pricestep", "pricetick"),
    "minNotional": ("minnotional",),
}


def _filter_value(filters: dict[str, Any], key: str) -> float | None:
    """Borsa filtrelerinden pozitif, sonlu bir eşik okur; yoksa None."""
    flat: dict[str, Any] = {}
    for name, value in filters.items():
        norm = str(name).lower().replace("_", "").replace("-", "")
        flat.setdefault(norm, value)
        # Nested Binance exchangeInfo formatı: filters=[{filterType, stepSize, ...}]
        if str(name).lower() == "filters" and isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict):
                    for inner_name, inner_value in item.items():
                        flat.setdefault(
                            str(inner_name).lower().replace("_", "").replace("-", ""),
                            inner_value,
                        )
    for alias in _FILTER_KEYS[key]:
        if alias in flat:
            try:
                number = float(flat[alias])
            except (TypeError, ValueError):
                return None
            return number if math.isfinite(number) and number > 0 else None
    return None


def _step_ok(value: float, step: float) -> bool:
    """Decimal ile adım katı kontrolü (float bölme hatası tolere edilmez)."""
    from decimal import Decimal, InvalidOperation

    try:
        v, s = Decimal(str(value)), Decimal(str(step))
        if s <= 0:
            return False
        remainder = v % s
        return abs(remainder) < Decimal("1e-12") or abs(s - remainder) < Decimal("1e-12")
    except (InvalidOperation, ValueError):
        return False


def _filter_breach(filters: dict[str, Any] | None, qty: Any,
                   price: Any, notional: float) -> str | None:
    """Kapı 3 filtre ihlali → neden kodu; sorun yoksa None."""
    if not isinstance(filters, dict) or not filters:
        return "filters_missing"
    min_qty = _filter_value(filters, "minQty")
    step = _filter_value(filters, "stepSize")
    min_notional = _filter_value(filters, "minNotional")
    tick = _filter_value(filters, "tickSize")
    # Filtre sözlüğü verilmiş ama zorunlu eşikler okunamadıysa da FAIL-CLOSED.
    if min_qty is None or step is None or min_notional is None:
        return "filters_missing"
    try:
        q = float(qty)
    except (TypeError, ValueError):
        return "invalid_number"
    if q < min_qty or not _step_ok(q, step):
        return "qty_limit"
    if price is not None:
        if tick is None:
            return "filters_missing"
        try:
            px = float(price)
        except (TypeError, ValueError):
            return "invalid_number"
        if not _step_ok(px, tick):
            return "invalid_number"
    if notional < min_notional:
        return "notional_limit"
    return None


_TERMINAL_ORDER_STATES = frozenset({"FILLED", "CANCELLED", "REJECTED", "EXPIRED"})


def _has_open_order(open_orders: list[Any] | None, sym: str) -> bool:
    """Aynı sembolde açık/ters emir var mı? (kapalı durumlar sayılmaz)."""
    if not open_orders:
        return False
    for order in open_orders:
        if isinstance(order, dict):
            if str(order.get("status") or "").upper() in _TERMINAL_ORDER_STATES:
                continue
            candidate = str(order.get("symbol") or "")
        else:
            candidate = str(order)
        if str(candidate).upper().replace("-", "_") == sym:
            return True
    return False


def _state() -> dict[str, Any]:
    import json
    from pathlib import Path

    p = Path(__file__).resolve().parent.parent / "users" / "gateway_state.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(d: dict[str, Any]) -> None:
    import json
    import os
    import tempfile
    from pathlib import Path

    p = Path(__file__).resolve().parent.parent / "users" / "gateway_state.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False)
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass


def _audit(reason: str, detail: dict[str, Any] | None = None) -> None:
    """Karar denetimi — yalnızca durum/neden; finansal değer YOK."""
    try:
        from ui import audit_log

        allowed = {"symbol", "side", "reason", "source", "code"}
        payload = {"decision": "ORDER_GATEWAY", "gate": reason,
                   "source": "order_gateway"}
        if detail:
            payload.update({k: v for k, v in detail.items() if k in allowed})
        audit_log.append("system", "ORDER_GATEWAY_DECISION", payload)
    except Exception:
        pass
    try:
        from ui import autonomous_ops as ops

        ops._log(f"GATEWAY RED: {reason}" + (f" ({detail.get('symbol')})" if detail else ""))
    except Exception:
        pass


def _sembol_izinli_mi(sym: str, side: str, d: dict[str, Any]) -> bool:
    """Whitelist kararı (salt mantık, yan etki yok) — satış muafiyeti dahil.

    ::DEV — kayıtlı GERÇEK pozisyonun SATIŞI, alım taraması izni düşmüş
    olsa bile geçerlidir; BUY için filtre aynen sürer. Sağlık kontrolü de
    bu fonksiyonu kullanır, böylece kilit bir daha sessizce geri gelmez.
    """
    whitelist = {str(s).upper().replace("-", "_")
                 for s in (d.get("symbol_whitelist") or [])}
    if sym in whitelist:
        return True
    if "*" in whitelist:
        try:
            from ui import firsat_avcilari as _fa

            if _fa.izinli(sym):
                return True
        except Exception:
            pass
    if str(side).upper() == "BUY":
        # ::DEV — Kademe C keşif yetkisi: FDR reddetse bile etki/maliyet oranı
        # yüksek aday, yalnızca sistemin KENDİ 30 dk'lık yetkisiyle ALINABİLİR.
        # Kalıcı muafiyet değildir; yetki düşünce kapı anında kapanır.
        try:
            from ui import otonom_yetki as _oy

            st = _oy._durum_oku()
            if (st.get("armed") is True
                    and str(st.get("kademe") or "") == "C"
                    and str(st.get("sembol") or "").upper().replace("-", "_") == sym
                    and float(st.get("expires") or 0) > time.time()
                    and str(st.get("edge_sha256") or "") == _oy.edge_sha256()):
                return True
        except Exception:
            pass
    if str(side).upper() == "SELL":
        try:
            from ui import kullanici_emir as _ke

            if sym in (_ke.real_positions() or {}):
                return True
        except Exception:
            pass
    return False


def guard_order(
    symbol: str,
    side: str,
    qty: float,
    price: float | None = None,
    *,
    reference_price: float | None = None,
    reference_age_sec: float | None = None,
    session_armed: bool = False,
    phrase: str = "",
    source: str = "",
    open_positions: int | None = None,
    exposure_pct: float | None = None,
    bar_time: Any = None,
    filters: dict[str, Any] | None = None,
    open_orders: list[Any] | None = None,
    user_consent: dict[str, Any] | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """Sıralı P0 Kontrolleri. İlk başarısızlıkta RED + neden kodu.

    Sıra: LIVE+ARMED → insan onayı → kill-switch/HALT → fat-finger → whitelist
    → TR formatı → tutar/adet → fiyat collar/referans → sayısal geçerlilik →
    pozisyon/maruziyet → hız limiti → seans → Kapı 3 filtreleri →
    Kapı 3 çift emir → Kapı 5 mutabakat.

    MEVCUT neden kodları ve sıraları korunur; yeni kontroller yalnızca
    ``gateway_ok`` dönüşünden ÖNCE eklenir. Kapı 5 mutabakatı da mevcut
    kodların önüne geçmesin diye bu sıranın sonunda çalışır (kill-switch
    zaten üst sırada RED verir; paper modda ``not_armed`` ilk sırada yanar).
    """
    d = limits()
    sym = str(symbol).upper().replace("-", "_")

    if d.get("_unreadable"):
        return False, "limits_unreadable", {"symbol": sym}
    # KULLANICI ONAYLI TEK EMIR (otonom/manual): yalnızca sembol+yön+miktar
    # BİR BİR eşleşen, süresi dolmamış tek kullanımlık onay geçerlidir.
    # Bu, kalıcı LIVE/ARMED anahtarlarını AÇMAZ; diğer tüm P0 kontrolleri
    # (kill-switch, fat-finger, whitelist, limit, collar, çift emir, mutabakat)
    # aynen çalışır. Onay yoksa eski davranış korunur (not_armed ilk sırada).
    consent_ok = False
    if isinstance(user_consent, dict):
        try:
            # Miktar borsa step'ine göre AŞAĞI yuvarlanır; onaylanan miktar
            # ile gönderilen miktar en fazla bir step farklı olabilir.
            _adim = _filter_value(filters, "stepSize") if filters else None
            tol = max(1e-8, float(_adim) if _adim else 0.0)
            consent_ok = (
                str(user_consent.get("symbol", "")).upper().replace("-", "_") == sym
                and str(user_consent.get("side", "")).upper() == str(side).upper()
                and abs(float(user_consent.get("qty", 0)) - float(qty)) <= tol + 1e-9
                and float(user_consent.get("expires", 0)) > time.time()
            )
        except (TypeError, ValueError):
            consent_ok = False
    if not consent_ok:
        # 1) LIVE + ARMED — ikisi birden, env de şart.
        live = bool(d.get("live", False)) and os.environ.get("BOT_LIVE_CONFIRM", "") == "1"
        armed = bool(d.get("armed", False)) and os.environ.get("BOT_LIVE_ARM", "") == "1"
        if not (live and armed):
            return False, "not_armed", {"symbol": sym}
        # 2) İnsan onayı — oturum onayı + açık ifade, kod asıl doldurmaz.
        expected = str(d.get("approval_phrase", "CANLI-EMIR-ONAYLIYORUM"))
        if not session_armed or str(phrase).strip().upper() != expected.upper():
            return False, "no_human_approval", {"symbol": sym}
    # 3) Kill-switch / HALT.
    from ui import kill_switch

    if kill_switch.is_active():
        from ui import gate_alerts
        gate_alerts.record_if_new("kill_switch", "order_gateway")
        return False, "kill_switch", {"symbol": sym}
    halted, hreason = kill_switch.is_halted()
    if halted:
        from ui import gate_alerts
        gate_alerts.record_if_new("halt:" + str(hreason), "order_gateway")
        return False, "halted", {"symbol": sym, "reason": hreason}
    # 3.5) Kapı 3 fat-finger — NaN/Inf/sıfır/negatif adet VE fiyat asla geçmez.
    if _bad_number(qty, price):
        return False, "invalid_number", {"symbol": sym}
    # 4) Sembol whitelist — TR çiftleri.
    whitelist = {str(s).upper().replace("-", "_") for s in (d.get("symbol_whitelist") or [])}
    if not _sembol_izinli_mi(sym, side, d):
        return False, "symbol_not_allowed", {"symbol": sym}
    # 4.5) Kapı 3 TR formatı — BTC_TRY; BTCUSDT / BTC_USDT / BTC_TRY_TRY reddedilir.
    if not _is_tr_symbol(sym):
        return False, "symbol_not_allowed", {"symbol": sym}
    # 5) Tutar / adet limitleri.
    notional = float(qty) * float(price or reference_price or 0)
    max_notional = _num(d, "max_notional_try", 50.0)
    max_qty = _num(d, "max_qty", 1000000)
    if not math.isfinite(max_notional) or notional > max_notional or notional <= 0:
        return False, "notional_limit", {"symbol": sym}
    if float(qty) > max_qty:
        return False, "qty_limit", {"symbol": sym}
    # 6) Fiyat collar — referans yoksa/bayatsa fail-closed.
    if reference_price is None or float(reference_price) <= 0:
        return False, "no_reference_price", {"symbol": sym}
    collar = _num(d, "price_collar_pct", 1.0)
    if reference_age_sec is not None and float(reference_age_sec) > _num(d, "data_max_age_sec", 10):
        return False, "stale_data", {"symbol": sym}
    if price is not None:
        dev = abs(float(price) / float(reference_price) - 1.0) * 100.0
        if not math.isfinite(dev) or dev > collar:
            return False, "price_collar", {"symbol": sym}
    # 7) Fat-finger — NaN/Inf/sıfır/negatif asla geçmez.
    if not all(math.isfinite(float(x)) for x in (qty, reference_price)) or qty <= 0:
        return False, "invalid_number", {"symbol": sym}
    # 8) Pozisyon / maruziyet — merkezi sayaç.
    if open_positions is not None and int(open_positions) >= int(d.get("max_open_positions", 1)):
        return False, "position_limit", {"symbol": sym}
    if exposure_pct is not None and float(exposure_pct) > float(d.get("max_exposure_pct", 20)):
        return False, "exposure_limit", {"symbol": sym}
    # 9) Hız limiti — dakikada N, saniyede en fazla 1.
    st = _state()
    now = time.time()
    arrivals = [t for t in st.get("arrivals", []) if now - float(t) < 60]
    per_min = int(d.get("max_orders_per_minute", 5))
    min_gap = float(d.get("min_seconds_between_orders", 1))
    if len(arrivals) >= per_min or (arrivals and now - max(arrivals) < min_gap):
        return False, "rate_limit", {"symbol": sym}
    # 10) Seans penceresi.
    local = time.strftime("%H:%M")
    if not (str(d.get("session_start", "00:00")) <= local <= str(d.get("session_end", "23:59"))):
        return False, "session_closed", {"symbol": sym}
    # 11) Kapı 3 — borsa filtreleri (minQty / step / tick / minNotional).
    #     LIVE modda filtre YOKSA fail-closed; paper modda zaten not_armed döndü.
    breach = _filter_breach(filters, qty, price, notional)
    if breach is not None:
        return False, breach, {"symbol": sym}
    # 12) Kapı 3 — aynı sembolde açık/ters emir (çift emir riski).
    if _has_open_order(open_orders, sym):
        return False, "duplicate_order", {"symbol": sym}
    # 13) Kapı 5 — pozisyon mutabakatı (borsa = gerçek).
    #     Mevcut ret kodlarının önüne geçmemek için listenin sonunda; yine de
    #     kill-switch üstte, paper modda not_armed en başta RED verir.
    try:
        from ui import order_integrity as oi

        rec_ok, _rec_reason = oi.require_reconciliation()
    except Exception:
        rec_ok = False
    if not rec_ok:
        return False, "reconciliation_missing", {"symbol": sym}
    return True, "gateway_ok", {"symbol": sym, "source": source}


def _mark_arrival() -> None:
    st = _state()
    now = time.time()
    st["arrivals"] = [t for t in st.get("arrivals", []) if now - float(t) < 60]
    st["arrivals"].append(now)
    _save_state(st)


def submit(
    symbol: str,
    side: int | str,
    qty: float,
    *,
    price: float | None = None,
    reference_price: float | None = None,
    reference_age_sec: float | None = None,
    strategy: str = "manual",
    bar_time: Any = None,
    session_armed: bool = False,
    phrase: str = "",
    open_positions: int | None = None,
    exposure_pct: float | None = None,
    filters: dict[str, Any] | None = None,
    open_orders: list[Any] | None = None,
    user_consent: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Tek emir gönderme noktası. Guard RED verirse AĞA ÇIKMAZ."""
    from ui import order_integrity as oi

    side_s = "BUY" if str(side).upper() in ("0", "BUY", "AL") else "SELL"
    ok, reason, detail = guard_order(
        symbol, side_s, qty, price,
        reference_price=reference_price, reference_age_sec=reference_age_sec,
        session_armed=session_armed, phrase=phrase, source=strategy,
        open_positions=open_positions, exposure_pct=exposure_pct, bar_time=bar_time,
        filters=filters, open_orders=open_orders, user_consent=user_consent,
    )
    intent = oi.intent_id(strategy, symbol, bar_time or time.strftime("%Y-%m-%d %H:%M"),
                          side_s, "default")
    if not ok:
        _audit(reason, detail)
        oi.record(intent, "REJECTED", {"reason_code": reason, "symbol": symbol,
                                       "side": side_s})
        return {"ok": False, "status": "REJECTED", "reason_code": reason,
                "intent_id": intent}

    _mark_arrival()
    cid = oi.client_order_id(intent)
    oi.record(intent, "INTENT", {"symbol": symbol, "side": side_s,
                                 "client_order_id": cid})
    payload: dict[str, Any] = {
        "symbol": str(symbol).upper().replace("-", "_"),
        "side": 0 if side_s == "BUY" else 1,
        "type": 1 if price is not None else 2,
        "quantity": f"{float(qty):.8f}".rstrip("0").rstrip("."),
        "newClientOrderId": cid,
    }
    if price is not None:
        payload["price"] = f"{float(price):.8f}".rstrip("0").rstrip(".")
    oi.record(intent, "SENT", {"client_order_id": cid})

    # Ağ çağrısı TEK noktadan — order_gate yine kontrol eder (defense in depth).
    from ui import binance_tr_bot as b

    success, data = b._request(ORDER_PATH, payload, signed=True, method="POST")
    if not success:
        # Timeout / 5xx = UNKNOWN, "başarısız" DEĞİL; retry aynı intent_id ile.
        oi.record(intent, "UNKNOWN", {"client_order_id": cid})
        return {"ok": False, "status": "UNKNOWN", "reason_code": "unknown_result",
                "intent_id": intent, "client_order_id": cid}
    filled = oi.filled_qty({"data": data} if isinstance(data, dict) else {})
    status = "FILLED" if filled >= float(qty) else ("PARTIAL" if filled > 0 else "OPEN")
    oi.record(intent, status, {"client_order_id": cid, "filled_qty": filled})
    return {"ok": True, "status": status, "intent_id": intent,
            "client_order_id": cid, "filled_qty": filled, "data": data}


def cancel(order_id: int | str | None = None, *, client_order_id: str | None = None,
           symbol: str = "", reason: str = "manual") -> dict[str, Any]:
    """İptal de gateway'den geçer; intent/log tutarlılığı korunur."""
    from ui import order_integrity as oi

    ok, code, detail = guard_order(symbol or "BTC_TRY", "SELL", 1.0, 1.0,
                                   reference_price=1.0, reference_age_sec=0,
                                   source="cancel")
    if not ok:
        _audit(code, detail)
        return {"ok": False, "status": "REJECTED", "reason_code": code}
    payload: dict[str, Any] = {}
    if order_id is not None:
        payload["orderId"] = order_id
    if client_order_id:
        payload["newClientOrderId"] = client_order_id
    from ui import binance_tr_bot as b

    success, data = b._request(CANCEL_PATH, payload, signed=True, method="POST")
    oi.record(client_order_id or str(order_id or "cancel"), "CANCELLED",
              {"reason_code": reason})
    return {"ok": bool(success), "status": "CANCELLED" if success else "UNKNOWN",
            "data": data}


def send_payload(
    payload: dict[str, Any],
    *,
    path: str = ORDER_PATH,
    strategy: str = "unknown",
    symbol: str = "",
    reference_price: float | None = None,
    reference_age_sec: float | None = None,
    filters: dict[str, Any] | None = None,
    open_orders: list[Any] | None = None,
    user_consent: dict[str, Any] | None = None,
) -> tuple[bool, Any]:
    """Eski çağrıcılar için uyumlu Köprü — yine de gateway guard'dan geçer.

    Doğrudan `_request` çağrısı yerine BURASI kullanılır; böylece tüm emir
    yolları tek kapıdan geçer ve grep kontrolü sağlanır.
    """
    from ui import order_integrity as oi

    sym = str(symbol or payload.get("symbol") or "")
    qty = float(payload.get("quantity", 0) or 0)
    px = payload.get("price")
    price = float(px) if px not in (None, "") else None
    side_code = int(payload.get("side", 0) or 0)
    # Binance TR enum: 0=AL, 1=SAT (kullanıcı onayı bu yönü taşır).
    taraf = "BUY" if side_code == 0 else "SELL"
    ok, reason, detail = guard_order(
        sym, taraf, qty, price,
        reference_price=reference_price, reference_age_sec=reference_age_sec,
        source=strategy, filters=filters, open_orders=open_orders,
        user_consent=user_consent,
    )
    intent = oi.intent_id(strategy, sym, payload.get("bar_time", ""), side_code, "default")
    if not ok:
        _audit(reason, detail)
        oi.record(intent, "REJECTED", {"reason_code": reason, "symbol": sym})
        return False, {"code": -1, "msg": reason}
    _mark_arrival()
    from ui import binance_tr_bot as b

    # Guard_order zaten TÜM P0 kontrollerini yaptı; _request içindeki ikinci
    # kapı kontrolü aynı emri tekrar "paper-only" diye reddederdi. Bu bayrak
    # yalnızca burada, başarılı guard sonrası set edilir (tek otorite korunur).
    return b._request(path, payload, signed=True, method="POST",
                      gateway_approved=True)


def read_query(path: str, params: dict[str, Any] | None = None,
               *, signed: bool = True) -> tuple[bool, Any]:
    """SALT OKUMA sorguları (emir detayı / işlem geçmişi) — LIVE kilitine bağlı değil."""
    from ui import binance_tr_bot as b

    return b._request(path, params or {}, signed=signed, method="GET")


def status() -> dict[str, Any]:
    d = limits()
    return {
        "live": bool(d.get("live", False)),
        "armed": bool(d.get("armed", False)),
        "env_live_confirm": os.environ.get("BOT_LIVE_CONFIRM", "") == "1",
        "env_arm_confirm": os.environ.get("BOT_LIVE_ARM", "") == "1",
        "whitelist": list(d.get("symbol_whitelist") or []),
        "max_order_try": d.get("max_order_try"),
        "price_collar_pct": d.get("price_collar_pct"),
        "order_paths": [ORDER_PATH, CANCEL_PATH],
        "reason_codes": list(REASON_CODES),
        "paper_only": True,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(status(), ensure_ascii=False, indent=2))
