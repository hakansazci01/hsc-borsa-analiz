"""
Binance TR adapter — global Binance'den AYRI borsa.

Farklar:
- Base URL: https://www.binance.tr (global Binance degil)
- Imzali hesap: GET /open/v1/account/spot
- Emir: yaln?zca ui/order_gateway.py ?zerinden (tek kap?, default-deny)
- Piyasa verisi: TEK kaynak KLINES_BASE (Binance TR /open/v1); sembolde "_" kaldirilir

Anahtarlar yalnizca secrets.toml [binance_tr] bolumunden okunur; asla gosterilmez
veya gunluge yazilmaz. Varsayilan olarak emirler KILITLIDIR: config.yaml
binance_tr.enabled acik olmali, yerel/ortam kilidi, onay ifadesi, oturum onayi
ve canli mod ek ortam kilidi gerekir. Idempotency ve denetim kaydi vardir.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import TYPE_CHECKING, Any

from borsa_bot.config import Config
from ui import audit_log, auth, gecikme, live_guard, log_store
from ui.secrets_access import get

if TYPE_CHECKING:
    import pandas as pd

ARM_FILE = "binance_tr_armed.json"
BASE = "https://www.binance.tr"
# TEK piyasa verisi kaynağı — global Binance URL'si üretim kodunda YOK.
KLINES_BASE = "https://www.binance.tr/open/v1"
MARKET_BASE = KLINES_BASE  # diğer modüller için geriye uyumlu takma ad
# Order book / depth yalnızca api.binance.me üzerinden (TR spot piyasası).
DEPTH_BASE = "https://api.binance.me/api/v3"
CLOCK_TOLERANCE_MS = 5000
_CLOCK_BLOCKED = False


def cfg(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    if settings and isinstance(settings.get("binance_tr"), dict):
        return settings["binance_tr"]
    return dict(Config().get("binance_tr", default={}))


def _trading_value(key: str, default: Any) -> Any:
    """config.yaml trading.* değeri — okunamazsa fail-closed varsayılan."""
    try:
        return Config().get("trading", key, default=default)
    except Exception:
        return default


def _age_limit() -> float:
    try:
        limit = float(_trading_value("data_max_age_sec", 10.0))
    except (TypeError, ValueError):
        return 10.0
    return limit if math.isfinite(limit) and limit >= 0 else 10.0


def data_freshness(ts_or_age: Any) -> bool:
    """Veri tazeliği — fail-closed. Eksik/bozuk/eski girdi → False.

    ``ts_or_age`` sayısal yaş (sn), epoch saniye/milisaniye, ``datetime``
    veya ISO tarih dizisi olabilir. Eşik config.yaml trading.data_max_age_sec
    (varsayılan 10 sn). Bağımlı modüller bu yardımcıyı LAZİM import eder.
    """
    if ts_or_age is None or isinstance(ts_or_age, bool):
        return False
    try:
        if isinstance(ts_or_age, datetime):
            age = time.time() - ts_or_age.timestamp()
        elif isinstance(ts_or_age, (int, float)):
            value = float(ts_or_age)
            if value > 1e11:       # epoch ms
                age = time.time() - value / 1000.0
            elif value > 1e9:      # epoch sn
                age = time.time() - value
            else:                  # yaş (sn)
                age = value
        elif isinstance(ts_or_age, str):
            text = ts_or_age.strip()
            if not text:
                return False
            try:
                value = float(text)
            except ValueError:
                value = 0.0
                text_iso = text.replace("Z", "+00:00")
                moment = datetime.fromisoformat(text_iso)
                age = time.time() - moment.timestamp()
            else:
                if value > 1e11:
                    age = time.time() - value / 1000.0
                elif value > 1e9:
                    age = time.time() - value
                else:
                    age = value
        else:
            return False
    except (TypeError, ValueError, OverflowError, OSError):
        return False
    return math.isfinite(age) and age >= 0 and age <= _age_limit()


def require_fresh(age_sec: Any) -> bool:
    """Emir öncesi tazelik kapısı — yaş yoksa/eskiyse False (fail-closed)."""
    return data_freshness(age_sec)


def clock_blocked() -> bool:
    """-1021 sonrası clock doğrulanamadıysa emirler bloke."""
    return _CLOCK_BLOCKED


def clock_offset_ms() -> int | None:
    """Sunucu saati - yerel saat (ms). Ölçülemezse None (fail-closed)."""
    try:
        with urllib.request.urlopen(BASE + "/open/v1/time", timeout=5) as resp:
            payload = json.loads(resp.read().decode())
        body = payload.get("data", payload) if isinstance(payload, dict) else {}
        return int(body["serverTime"]) - int(time.time() * 1000)
    except Exception:
        return None


def clock_synced() -> bool:
    """Sunucu saatiyle sapma ≤ 5000 ms ise True, aksi halde False."""
    offset = clock_offset_ms()
    return offset is not None and abs(offset) <= CLOCK_TOLERANCE_MS


def configured() -> bool:
    return bool(get("binance_tr", "api_key") and get("binance_tr", "secret_key"))


def is_local_armed() -> bool:
    data = auth.read_json(auth.USERS_DIR / ARM_FILE, {})
    return bool(data.get("armed")) if isinstance(data, dict) else False


def set_local_armed(enabled: bool) -> None:
    auth.write_json(auth.USERS_DIR / ARM_FILE, {
        "armed": bool(enabled), "at": auth._now(),
    })


def _symbol(symbol: str) -> str:
    """BTC_TRY / BTC-USDT -> BTC_USDT (Binance TR formagi)."""
    value = str(symbol).upper().replace("-", "_").replace("/", "_")
    return value if "_" in value else value[:-4] + "_" + value[-4:]


@gecikme.olculu("tr_api", sonuc_fn=gecikme.ikili_sonuc)
def _request(
    path: str,
    params: dict[str, Any] | None = None,
    *,
    signed: bool = False,
    method: str = "GET",
    _retry: int = 1,
    gateway_approved: bool = False,
    is_cancel: bool = False,
) -> tuple[bool, Any]:
    global _CLOCK_BLOCKED
    # MERKEZİ EMİR KAPISI — tüm yazma/emir istekleri burada durdurulur.
    # Okuma istekleri (bakiye, fiyat, mum, emir sorgulama) etkilenmez.
    from ui import order_gate

    # P0-5 — İPTAL YOLU: risk AZALTAN tek yönlü işlem. Saat bloğu, 429/HALT ve
    # -1021 retry'ı iptali durduramaz; iptal TEK deneme ile gönderilir.
    # (order_gateway ile dairesel import olmasın diye yol sonundan tanınır.)
    cancel_call = bool(is_cancel) or str(path).rstrip("/").endswith("/cancel")
    # gateway_approved yalnızca order_gateway.send_payload/cancel tarafından,
    # tüm P0 kontrolleri geçtikten sonra set edilir.
    if not gateway_approved:
        allowed, why = order_gate.guard(method, path)
        if not allowed:
            if "kill_switch" in str(why) or "halt" in str(why):
                from ui import gate_alerts
                gate_alerts.record_if_new(str(why)[:120], "network_gate")
            return False, {"code": -1, "msg": why, "sent": False}
    # -1021 sonrası saat doğrulanamadıysa sonraki emirler de bloke.
    # İSTİSNA: acil iptal — açık emri bırakmak saat kaymasından daha büyük risktir.
    if str(method).upper() != "GET" and _CLOCK_BLOCKED and not cancel_call:
        return False, {"code": -1, "sent": False,
                       "msg": "API -1021: clock senkronizasyonu doğrulanamadı — "
                              "emirler bloke"}

    params = dict(params or {})
    headers: dict[str, str] = {"Accept": "application/json"}
    if signed:
        if not configured():
            return False, {"code": -1, "msg": "Binance TR anahtarı yok",
                           "sent": False}
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = 5000
        query = urllib.parse.urlencode(params)
        signature = hmac.new(
            get("binance_tr", "secret_key").encode(), query.encode(), hashlib.sha256
        ).hexdigest()
        query += "&signature=" + signature
        headers["X-MBX-APIKEY"] = get("binance_tr", "api_key")
    else:
        query = urllib.parse.urlencode(params)

    url = BASE + path + ("?" + query if query else "")
    try:
        req = urllib.request.Request(
            url, data=b"" if method == "POST" else None, headers=headers, method=method
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return True, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        # 429 = rate limit, 418 = IP ban başlangıcı. Retry-After'a uy.
        if exc.code in (429, 418):
            try:
                raw_wait = float(exc.headers.get("Retry-After", 1) or 1)
            except (TypeError, ValueError):
                raw_wait = 1.0
            wait = min(max(raw_wait, 0.0), 60.0)
            # İptal yolu: 429/HALT/retry YOK — acil iptal HALT tetiklemez.
            if cancel_call:
                return (False, (f"HTTP {exc.code}: rate limit — iptal TEK deneme, "
                               f"{wait:.0f} sn sonra elle tekrar denenmeli"))
            if exc.code == 429 and bool(_trading_value("halt_on_429", True)):
                # 429 patlaması -> HALT. Asla retry YOK (IP ban / spam engeli).
                try:
                    from ui import kill_switch
                    kill_switch.halt("reject_burst")
                except Exception:
                    # F8/F9 — HALT yazılamazsa kill-switch ile koru;
                    # halt write failure'ı sessizce geçme.
                    try:
                        from ui import kill_switch
                        kill_switch.engage(reason="reject_burst", actor="reject_burst")
                    except Exception:
                        import logging as _logging
                        _logging.getLogger(__name__).warning(
                            "HALT + kill-switch yazılamadı (429)")
                return (False, (f"HTTP 429: rate limit — HALT(reject_burst), "
                               f"Retry-After {wait:.0f} sn; retry YOK"))
            if _retry > 0 and exc.code == 429:
                time.sleep(wait)
                if not cancel_call:
                    trip = order_gate.trip_reason()
                    if trip:
                        return False, {"code": -1, "sent": False,
                                       "msg": f"F8 kill recheck on retry: {trip}",
                                       "sent": False}
                return _request(path, params, signed=signed, method=method,
                                _retry=_retry - 1,
                                gateway_approved=gateway_approved,
                                is_cancel=is_cancel)
            return False, f"HTTP {exc.code}: rate limit — {wait:.0f} sn beklenmeli"
        body = exc.read().decode()
        try:
            err = json.loads(body)
            code = int(err.get("code", 0) or 0)
            msg = str(err.get("msg", ""))[:120]
        except Exception:
            code, msg = 0, body[:120]
        if code == -1021:      # timestamp recvWindow dışı — SADECE doğrulanmış saatle retry
            if cancel_call:
                # İptal TEK deneme: clock sorgusu ve retry YOK; global saat
                # bloğu da bu denemeyle DEĞİŞTİRİLMEZ.
                return (False, ("API -1021: timestamp sapması — iptal TEK deneme "
                                "(retry yok); saat kayması düzeltilmeli"))
            if not clock_synced() or _retry <= 0:
                _CLOCK_BLOCKED = True
                return (False, ("API -1021: timestamp sapması — clock sync doğrulanamadı; "
                               "emirler bloke"))
            offset = clock_offset_ms()
            if offset is None:
                _CLOCK_BLOCKED = True
                return (False, ("API -1021: timestamp sapması — sunucu saati okunamadı; "
                               "emirler bloke"))
            time.sleep(0.3)
            params["timestamp"] = int(time.time() * 1000) + offset
            if not cancel_call:
                trip = order_gate.trip_reason()
                if trip:
                    return False, {"code": -1, "sent": False,
                                   "msg": f"F8 kill recheck on retry: {trip}"}
            return _request(path, params, signed=signed, method=method,
                            _retry=_retry - 1,
                            gateway_approved=gateway_approved,
                            is_cancel=is_cancel)
        if code == -1022:      # geçersiz imza — ASLA retry yapma
            return False, "API -1022: geçersiz imza (retry YOK — key/secret kontrol et)"
        if code == -2015:      # key / IP / izin — ASLA retry yapma
            return False, "API -2015: key/IP/izin hatası (retry YOK — sahibine haber ver)"
        if exc.code >= 500:
            return False, f"HTTP {exc.code}: execution status BELİRSİZ — clientId ile sorgula"
        return False, f"HTTP {exc.code}: {code} {msg}"
    except Exception as exc:
        return False, f"Bağlantı hatası ({type(exc).__name__})"


def account_status() -> dict[str, Any]:
    """GET /open/v1/account/spot — gerçek hesap verisi (bakiye yazdirilmaz)."""
    ok, data = _request("/open/v1/account/spot", signed=True)
    if not ok:
        return {"ok": False, "reason": str(data)}
    if isinstance(data, dict) and data.get("code") not in (0, None):
        return {"ok": False, "reason": f"API {data.get('code')}: {data.get('msg')}"}
    body = (data or {}).get("data") or {}
    # Binance TR bu alani "balances" degil "accountAssets" olarak dondurur.
    assets = body.get("accountAssets") or body.get("balances") or []
    balances = [
        {"asset": a.get("asset"), "free": a.get("free"), "locked": a.get("locked")}
        for a in assets
        if float(a.get("free", 0) or 0) > 0 or float(a.get("locked", 0) or 0) > 0
    ]
    return {
        "ok": True,
        "balances": balances[:10],
        "can_trade": bool(body.get("canTrade")),
        "can_withdraw": bool(body.get("canWithdraw")),
        "fields": sorted(body.keys())[:12],
    }


def klines(symbol: str, interval: str = "15m", limit: int = 100) -> pd.DataFrame | None:
    """Gerçek TR mum verisi — borsapy/BTCTurk üzerinden (global Binance YOK).

    Eski `www.binance.tr/open/v1/klines` endpoint'i 404 döndüğü için veri
    alınamıyordu; tek doğru yol `ui.tr_candles.fetch` kullanılır.
    """
    from ui import tr_candles

    return tr_candles.fetch(symbol, interval=interval, limit=limit)


def ticker_price(symbol: str) -> float | None:
    frame = klines(symbol, interval="1m", limit=1)
    if frame is None or frame.empty:
        return None
    return float(frame["Close"].iloc[-1])


def quick_signal(symbol: str) -> dict[str, Any]:
    """Binance TR 15m kapanmis mumlardan EMA9/20 + RSI7 sinyali."""
    frame = klines(symbol)
    if frame is None or len(frame) < 30:
        return {"decision": "BEKLE", "reason": "Yeterli mum verisi yok."}
    close = frame["Close"]
    ema9 = close.ewm(span=9, adjust=False).mean()
    ema20 = close.ewm(span=20, adjust=False).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 7, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 7, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss.replace(0, float("nan")))
    price = float(close.iloc[-1])
    bull = ema9.iloc[-1] > ema20.iloc[-1] and float(rsi.iloc[-1]) > 50
    bear = ema9.iloc[-1] < ema20.iloc[-1] and float(rsi.iloc[-1]) < 50
    return {
        "decision": "AL" if bull else "SAT" if bear else "BEKLE",
        "price": price,
        "rsi": round(float(rsi.iloc[-1]), 1),
        "reason": "Binance TR 15m EMA9/20 + RSI7",
    }


def guard(
    symbol: str, qty: float, price: float, phrase: str = "",
    session_armed: bool = False, settings: dict[str, Any] | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    config = cfg(settings)
    reasons: list[str] = []
    # PAPER-ONLY — merkezi kapı kapalıysa emir asla gönderilmez.
    from ui import order_gate

    if not order_gate.allow_real_orders():
        reasons.append(order_gate.BLOCK_MESSAGE)
    if not bool(config.get("enabled", False)):
        reasons.append("config.yaml: binance_tr.enabled = false")
    if os.environ.get("HSC_BINANCE_TR_ARMED") != "YES" and not is_local_armed():
        reasons.append("Ortam kilidi yok (HSC_BINANCE_TR_ARMED veya paneldeki yerel kilit)")
    if str(phrase).strip() != str(config.get("confirmation_phrase", "HSC-BINANCE-TR-ARM")):
        reasons.append("Onay ifadesi eksik/yanlış")
    if not session_armed:
        reasons.append("Oturum onayı verilmedi")
    if not configured():
        reasons.append("Binance TR anahtarı yapılandırılmadı")
    if clock_blocked():
        reasons.append("API -1021: clock senkronizasyonu doğrulanamadı")
    if os.environ.get("HSC_BINANCE_TR_LIVE") != "YES":
        reasons.append("Canlı emir için HSC_BINANCE_TR_LIVE=YES gerekli")
    try:
        import streamlit as st

        if st.session_state.get("signals_off"):
            reasons.append("Kill switch açık")
    except Exception:
        pass
    allowed = [_symbol(s) for s in (config.get("allowed_symbols") or [])]
    if _symbol(symbol) not in allowed:
        reasons.append("Sembol izin listesinde yok")
    max_usdt = float(config.get("max_order_usdt", 50) or 50)
    if qty <= 0 or price <= 0 or qty * price > max_usdt:
        reasons.append(f"Emir tutarı sınırı aşıyor (≤ {max_usdt:,.0f} USDT)")
    return (not reasons), reasons, config


def execute(
    username: str, symbol: str, side: str, qty: float, price: float,
    phrase: str = "", session_armed: bool = False,
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ok, reasons, _config = guard(symbol, qty, price, phrase, session_armed, settings)
    if not ok:
        audit_log.append(username, "BINANCE_TR_EMIR_ENGELLENDI", {
            "symbol": symbol, "decision": side, "gate": "locked", "source": "binance tr kilidi",
            "idempotency_key": f"btrblock|{symbol}|{side}|{auth._now()[:16]}",
        })
        return {"ok": False, "reason": "Emir gönderilmedi: " + "; ".join(reasons)}

    sym = _symbol(symbol)
    key = f"btr|{username}|{sym}|{side}|{qty}|{round(price, 4)}|{auth._now()[:10]}"
    path = auth.user_dir(username) / live_guard.ORDERS_FILE
    for row in log_store.read(path, 500):
        if str(row.get("idempotency_key")) == key:
            return {"ok": False, "reason": "Bu emir zaten kayıtlı (tekrar gönderilmedi)."}

    side_code = 0 if str(side).upper() in ("BUY", "AL") else 1
    # P0-20 — SÖZLEŞME HATTI: doğrulanmamış sinyal ağa ÇIKMAZ.
    from borsa_bot import signals as _sig
    from ui import sinyal_sozlesmesi as _ss

    try:
        _sinyal = _sig.sinyal_olustur(
            None, symbol=sym, side=("SELL" if side_code == 1 else "BUY"),
            qty=float(qty), price=float(price), strategy="manual_panel",
            reason=f"binance_tr.execute:{str(side).upper()}",
            meta={"kaynak": "binance_tr_bot.execute"})
    except _ss.SozlesmeIhlali as _exc:
        _ss.denetime_yaz({**_exc.as_dict(), "symbol": sym},
                         kaynak="binance_tr_bot.execute")
        return {"ok": False, "reason": f"{_exc.kod}:{_exc.alan}",
                "reason_code": _exc.kod, "alan": _exc.alan}
    _kapi = _ss.uretim_hatti(_sinyal, kaynak="binance_tr_bot.execute")
    if not _kapi["ok"]:
        return {"ok": False, "reason": f"{_kapi['reason_code']}:{_kapi['alan']}",
                "reason_code": _kapi["reason_code"], "alan": _kapi["alan"]}
    payload: dict[str, Any] = _ss.emir_yuku(_kapi["sinyal"], tip=1)
    payload["timeInForce"] = "GTC"
    from ui import order_gateway

    success, data = order_gateway.send_payload(
        payload, path=order_gateway.ORDER_PATH,
        request_fn=order_gateway._tr_venue_request_approved,
        strategy="manual_panel", symbol=sym)
    if isinstance(data, dict) and data.get("code") not in (0, None):
        success = False
        data = f"API {data.get('code')}: {data.get('msg')}"
    result = {"ok": bool(success), "data" if success else "reason": data}
    log_store.append(path, {
        "time": auth._now(), "symbol": sym, "decision": str(side).upper(),
        "side": side, "qty": qty, "price": price, "ok": bool(success),
        "broker": "binance_tr", "testnet": False,
        "order_id": (data or {}).get("data", {}).get("orderId") if isinstance(data, dict) else None,
        "source": "binance_tr", "idempotency_key": key,
    })
    audit_log.append(username, "BINANCE_TR_EMIR_DENEMESI", {
        "symbol": symbol, "decision": side, "gate": "ok" if success else "hata",
        "source": "binance_tr", "idempotency_key": key + "|audit",
    })
    return result
