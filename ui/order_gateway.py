"""
TEK EMİR KAPISI (Single Order Gateway) — MUST-HAVE Bölüm 1-2.

Tüm emir / iptal / sorgu çağrıları YALNIZCA bu modülden geçer.
Gateway strateji kodundan bağımsızdır; strateji bug'ı limitleri gevşetemez.
LIVE=false varsayılan — hiçbir emir ağa çıkmaz.

HARD RULES: gerçek emir gönderilmez (kapı kapalı), secret loglanmaz,
bakiye/Kar/Zarar/emir ID bildirim veya log içine konmaz.
"""

from __future__ import annotations

import contextlib
import logging
import math
import os
import time
from typing import Any

_log = logging.getLogger(__name__)

# Bu dosya dışında "/open/v1/orders" literal İÇERMEZ — CI grep kontrolü buna bakar.
ORDER_PATH = "/open/v1/orders"
CANCEL_PATH = ORDER_PATH + "/cancel"
#: P0-17 — Binance TR OCO ucu (iki bacak TEK istekte; biri dolunca diğeri iptal).
OCO_PATH = ORDER_PATH + "/oco"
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
    # P0-51 — OCO/koruma durumu belirsizse yeni pozisyon RED.
    "oco_durumu_okunamadi", "oco_yoklamasi_belirsiz", "oco_yoklamasi_hata",
    "diger_bacak_iptal_basarisiz", "oco_bacak_durumu_belirsiz",
    # P0-3 — acil durum İPTAL kapısı (yeni emir için kullanılmaz).
    "invalid_order_id", "exchange_unavailable", "paper_only", "cancel_ok",
    "not_sent",
    "adapter_misconfigured",
    # P0-15 — sembol kuralı retleri (ui.emir_kurallari kanonik kodları).
    "fiyat_bandi_disi", "lot_adedi_gecersiz", "fiyat_adimi_gecersiz",
    "devre_kesici_aktif", "t_plus_2_bloke", "metadata_yok",
    # P0-11 — olay blackout kapısı (yeni giriş reddi / veri yok).
    "event_blackout", "event_data_unavailable",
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
        with contextlib.suppress(Exception):
            os.unlink(tmp)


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


def _cancel_audit(result: str, detail: dict[str, Any] | None = None) -> None:
    """İptal denetim kaydı — sonuç/neden yazılır; emir ID'si YAZILMAZ."""
    try:
        from ui import audit_log

        payload = {"decision": "ORDER_GATEWAY_CANCEL", "gate": "cancel",
                   "source": "order_gateway", "result": str(result)}
        for key in ("symbol", "side", "reason", "reason_code"):
            if detail and key in detail:
                payload[key] = detail[key]
        audit_log.append("system", "ORDER_GATEWAY_CANCEL", payload)
    except Exception:
        pass
    try:
        from ui import autonomous_ops as ops

        ops._log(f"İPTAL {result}" + (f" ({detail.get('reason_code')})" if detail else ""))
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

            if _oy.kademe_c_izinli(sym):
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


def _olay_blackout() -> dict[str, Any]:
    """P0-11 — olay blackout verisi. Veri okunamazsa FAIL-CLOSED döner."""
    try:
        from ui import event_risk

        return event_risk.blackout()
    except Exception as exc:  # import/hesap hatası da fail-closed
        _log.warning("olay blackout verisi okunamadı: %s", exc)
        return {"durum": "unavailable", "yeni_giris_engelli": True,
                "kod": "event_data_unavailable", "olay": None,
                "kalan_dk": None, "pencere_dk": 0,
                "mesaj": f"olay takvimi okunamadı ({type(exc).__name__}: {exc})"}


def _blackout_denetim(kod: str, detay: dict[str, Any]) -> None:
    """Ret gerekçesini log + denetim kaydına yazar (hangi olay, ne kadar kaldı)."""
    _log.warning("EMİR RED — %s: %s", kod, detay.get("mesaj"))
    try:
        from ui import state_store

        state_store.audit("EVENT_BLACKOUT", {"kod": kod, **detay})
    except Exception:
        pass
    try:
        from ui import gate_alerts

        gate_alerts.record_if_new(kod, "order_gateway", notify=False)
    except Exception:
        pass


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
    kapatma: bool | None = None,
    koruma: bool = False,
    positions: list[dict[str, Any]] | None = None,
    risk_ayar: dict[str, Any] | None = None,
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
    # P0-17 — risk AZALTAN (kapatma/azaltan) emir: varsayılan SELL.
    _kapatma = (str(side).upper() == "SELL") if kapatma is None else bool(kapatma)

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
        # 1) İNSAN CANLI KİLİDİ — TEK okuyucu (ui/order_gate.canli_bayraklar).
        #    P0-12: config/ENV bayrakları başka hiçbir yerde doğrudan okunmaz.
        from ui import order_gate as _og

        if not _og.canli_bayraklar(config=d).get("gateway"):
            return False, "not_armed", {"symbol": sym}
        # 2) İnsan onayı — oturum onayı + açık ifade, kod asıl doldurmaz.
        #    P0-17 — KORUMA emri (bracket/OCO bacağı) istisnası: pozisyon
        #    açıldıktan sonra stop/hedefin insan ifadesi beklememesi gerekir;
        #    canlı+armed kilidi (1. adım) YİNE zorunludur.
        expected = str(d.get("approval_phrase", "CANLI-EMIR-ONAYLIYORUM"))
        if not koruma and (not session_armed
                           or str(phrase).strip().upper() != expected.upper()):
            return False, "no_human_approval", {"symbol": sym}
    # 3) Kill-switch / HALT — YENİ RİSK İÇİN. Kapatma emri muaf (P0-17).
    from ui import kill_switch

    if _kapatma:
        pass
    elif kill_switch.is_active():
        from ui import gate_alerts
        gate_alerts.record_if_new("kill_switch", "order_gateway")
        return False, "kill_switch", {"symbol": sym}
    halted, hreason = kill_switch.is_halted()
    if halted and not _kapatma:
        from ui import gate_alerts
        gate_alerts.record_if_new("halt:" + str(hreason), "order_gateway")
        return False, "halted", {"symbol": sym, "reason": hreason}
    # 3.5) F12 — günlük/haftalık/drawdown risk brakeleri YENİ RİSK için
    # execution katmanında zorunlu; `check_gate` caller'larına bel bağlanmaz.
    if not _kapatma:
        try:
            from ui import risk_brakes as _rb

            _d = _rb.daily_loss_breached()
            if _d[0]:
                return False, "daily_loss", {"symbol": sym, "reason": _d[1]}
            _w = _rb.weekly_loss_breached()
            if _w[0]:
                return False, "weekly_loss", {"symbol": sym, "reason": _w[1]}
            _bal = _rb.portfolio_balance()
            _bal_f = float(_bal)
            if not math.isfinite(_bal_f):
                raise ValueError("portfolio_balance sonlu değil")
            _dd = _rb.drawdown_breached(_bal_f)
            if _dd[0]:
                return False, "drawdown", {"symbol": sym, "reason": _dd[1]}
        except Exception as exc:
            return False, "risk_brakes_unreadable", {
                "symbol": sym, "reason": type(exc).__name__}
        # 3.5b) İş 3 — iki ardışık mutabakat farkı yeni girişi kilitler;
        # kapatma/azaltma (SELL) muaf kalır.
        if str(side).upper() in ("BUY", "AL"):
            try:
                from ui import reconciliation as _rec

                _rec_ok, _rec_why = _rec.entry_gate()
            except Exception:
                _rec_ok, _rec_why = False, "reconciliation_gate_unreadable"
            if not _rec_ok:
                return False, "reconciliation_drift", {
                    "symbol": sym, "reason": _rec_why}
        # 3.5c) İş 3 — portföy risk sınırları (toplam/sembol/nominal) yalnız
        # yeni girişte uygulanır; çağıran pozisyon listesi/ayar verdiyse.
        if (str(side).upper() in ("BUY", "AL")
                and (positions is not None or risk_ayar is not None)):
            try:
                from ui import portfoy_riski as _pr

                _pk = _pr.kontrol(positions or [], yeni_sembol=sym,
                                  yeni_nominal=notional, kasa=_bal_f,
                                  ayar=risk_ayar)
            except Exception as exc:
                _pk = {"ok": False, "reason": f"risk_okunamadi:{type(exc).__name__}"}
            if not _pk.get("ok"):
                return False, "position_limit", {
                    "symbol": sym, "reason": str(_pk.get("reason") or "")}
    # 3.6) P0-11 — OLAY BLACKOUT: yeni GİRİŞ emri olay penceresinde RED.
    # Risk AZALTAN işlemler (SATIŞ: pozisyon kapatma/azaltma) ve iptal MUAF.
    if str(side).upper() == "BUY":
        b = _olay_blackout()
        if b.get("yeni_giris_engelli"):
            kod = str(b.get("kod") or "event_blackout")
            detay = {"symbol": sym, "yon": "BUY",
                     "mesaj": str(b.get("mesaj") or kod),
                     "olay": b.get("olay"), "kalan_dk": b.get("kalan_dk"),
                     "pencere_dk": b.get("pencere_dk"), "veri": b.get("veri")}
            _blackout_denetim(kod, detay)
            return False, kod, detay
    # 3.5) Kapı 3 fat-finger — NaN/Inf/sıfır/negatif adet VE fiyat asla geçmez.
    if _bad_number(qty, price):
        return False, "invalid_number", {"symbol": sym}
    # 4) Sembol whitelist — TR çiftleri.
    {str(s).upper().replace("-", "_") for s in (d.get("symbol_whitelist") or [])}
    if not _sembol_izinli_mi(sym, side, d):
        return False, "symbol_not_allowed", {"symbol": sym}
    # 4.5) Kapı 3 TR formatı — BTC_TRY; BTCUSDT / BTC_USDT / BTC_TRY_TRY reddedilir.
    if not _is_tr_symbol(sym):
        return False, "symbol_not_allowed", {"symbol": sym}
    # 5) Tutar / adet limitleri.
    notional = float(qty) * float(price or reference_price or 0)
    max_notional = _num(d, "max_notional_try", 50.0)
    max_qty = _num(d, "max_qty", 1000000)
    if not _kapatma and (not math.isfinite(max_notional)
                         or notional > max_notional or notional <= 0):
        return False, "notional_limit", {"symbol": sym}
    if float(qty) > max_qty:
        return False, "qty_limit", {"symbol": sym}
    # 6) Fiyat collar — referans yoksa/bayatsa fail-closed.
    if reference_price is None or float(reference_price) <= 0:
        return False, "no_reference_price", {"symbol": sym}
    collar = _num(d, "price_collar_pct", 1.0)
    if reference_age_sec is not None and float(reference_age_sec) > _num(d, "data_max_age_sec", 10):
        return False, "stale_data", {"symbol": sym}
    if price is not None and not _kapatma:
        dev = abs(float(price) / float(reference_price) - 1.0) * 100.0
        if not math.isfinite(dev) or dev > collar:
            return False, "price_collar", {"symbol": sym}
    # 7) Fat-finger — NaN/Inf/sıfır/negatif asla geçmez.
    if not all(math.isfinite(float(x)) for x in (qty, reference_price)) or qty <= 0:
        return False, "invalid_number", {"symbol": sym}
    # 8) Pozisyon / maruziyet — merkezi sayaç.
    if not _kapatma and open_positions is not None and int(open_positions) >= int(d.get("max_open_positions", 1)):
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
    if not _kapatma and not (str(d.get("session_start", "00:00")) <= local <= str(d.get("session_end", "23:59"))):
        return False, "session_closed", {"symbol": sym}
    # 11) Kapı 3 / P0-15 — sembol kuralları TEK motordan (ui.emir_kurallari):
    #     lot adımı, fiyat adımı, asgari tutar, fiyat bandı, devre kesici, T+2.
    #     LIVE modda metadata YOKSA fail-closed; paper modda not_armed zaten üstte.
    from ui import emir_kurallari as ek

    _f = filters if isinstance(filters, dict) and filters else {}
    karar = ek.validate(
        {"symbol": sym, "side": side, "qty": qty, "price": price,
         "notional": notional, "kapatma": str(side).upper() == "SELL",
         "iptal": False},
        {"step": _filter_value(_f, "stepSize"),
         "min_qty": _filter_value(_f, "minQty"),
         "tick": _filter_value(_f, "tickSize"),
         "min_notional": _filter_value(_f, "minNotional"),
         "reference_price": reference_price, "band_pct": collar,
         "circuit_breaker": None,  # adım 3 (kill/HALT) zaten RED eder
         "t_plus_2": {"etiket": "T+2 takas (satış yasağı değil)"}},
        strict=False,
    )
    if not karar["ok"]:
        return False, ek.legacy_code(karar["reason_code"]), {
            "symbol": sym, "kural": karar["reason_code"],
            "eksik": karar.get("eksik") or [],
            "notlar": karar.get("notes") or {}}
    # 12) Kapı 3 — aynı sembolde açık/ters emir (çift emir riski).
    if not _kapatma and _has_open_order(open_orders, sym):
        return False, "duplicate_order", {"symbol": sym}
    # 13) Kapı 5 — pozisyon mutabakatı (borsa = gerçek).
    #     Mevcut ret kodlarının önüne geçmemek için listenin sonunda; yine de
    #     kill-switch üstte, paper modda not_armed en başta RED verir.
    try:
        from ui import order_integrity as oi

        rec_ok, _rec_reason = oi.require_reconciliation()
    except Exception:
        rec_ok = False
    if not rec_ok and not _kapatma:
        return False, "reconciliation_missing", {"symbol": sym}
    # 14) P0-51 — OCO durumu okunamıyor ya da son yoklamada iptal/yoklama
    #     hatası varsa YENİ POZİSYON AÇILMAZ (kapatma/azaltma emirleri muaf).
    if not _kapatma:
        try:
            from ui import oco as _oco

            _oco_ok, _oco_neden = _oco.yeni_pozisyon_kapisi()
        except Exception:
            _oco_ok, _oco_neden = False, "oco_durumu_okunamadi"
        if not _oco_ok:
            from ui import gate_alerts

            gate_alerts.record_if_new(_oco_neden, "order_gateway")
            return False, _oco_neden, {"symbol": sym}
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
    sinyal: Any = None,
    max_yas_sec: float | None = None,
) -> dict[str, Any]:
    """Tek emir gönderme noktası. Guard RED verirse AĞA ÇIKMAZ.

    P0-19 — ``sinyal`` verilirse sembol/yön/adet/fiyat SÖZLEŞMEDEN gelir ve
    sözleşme ilk kontrol olarak doğrulanır; ihlal **ağa çıkmadan** alanın
    ret kodu (``reason_code``) + ``kategori="sozlesme_ihlali"`` + ``alan``
    ile döner ve denetim günlüğüne yazılır. ``max_yas_sec`` veri tazeliği
    sınırıdır (``None`` → sözleşme varsayılanı).
    """
    from ui import order_integrity as oi

    if sinyal is not None:
        from ui import sinyal_sozlesmesi as ss

        try:
            _s = ss.dogrula_ve_al(sinyal, max_yas_sec=max_yas_sec)
        except ss.SozlesmeIhlali as exc:
            _audit("sozlesme_ihlali",
                   {"symbol": str(getattr(sinyal, "symbol", "") or ""),
                    "reason": exc.alan, "source": str(strategy)})
            return {"ok": False, "status": "REJECTED",
                    "reason_code": exc.kod, "kategori": exc.as_dict()["kategori"],
                    "alan": exc.alan,
                    "mesaj": exc.mesaj}
        symbol, side, qty = _s.symbol, _s.side.value, _s.qty
        if price is None:
            price = _s.price
        strategy = _s.strategy or strategy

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

    # P0-16 — tek gönderim noktası (niyet defteri + tek deneme).
    success, data = _defterli_gonder(
        payload, path=ORDER_PATH, request_fn=b._request, sym=str(symbol),
        taraf=side_s, qty=float(qty), price=price, strategy=strategy,
        bar_time=bar_time)
    if isinstance(data, dict) and data.get("duplicate"):
        # Aynı niyet zaten gönderilmiş: YENİ EMİR YOK.
        oi.record(intent, "REJECTED", {"client_order_id": cid,
                                       "reason_code": "duplicate_intent"})
        return {"ok": False, "status": "REJECTED",
                "reason_code": "duplicate_intent", "duplicate": True,
                "defter_state": data.get("state"),
                "intent_id": intent, "client_order_id": cid}
    if not success:
        # Timeout / 5xx = UNKNOWN, "başarısız" DEĞİL; defterde bilinmiyor kalır
        # ve mutabakat borsaya sorar (körlemesine resend YOK).
        oi.record(intent, "UNKNOWN", {"client_order_id": cid})
        return {"ok": False, "status": "UNKNOWN", "reason_code": "unknown_result",
                "defter_state": (data or {}).get("defter_state") if isinstance(data, dict) else None,
                "intent_id": intent, "client_order_id": cid}
    filled = oi.filled_qty({"data": data} if isinstance(data, dict) else {})
    status = "FILLED" if filled >= float(qty) else ("PARTIAL" if filled > 0 else "OPEN")
    oi.record(intent, status, {"client_order_id": cid, "filled_qty": filled})
    # P0-16 — kısmi dolum: kalan aynı niyette küçülür (çift sayım yok).
    if (isinstance(data, dict) and data.get("intent_key")
            and 0 < filled < float(qty)):
        from ui import emir_defteri as ed

        ed.kismi_dolum(str(data["intent_key"]), dolan=filled,
                       kalan=float(qty) - filled)
    return {"ok": True, "status": status, "intent_id": intent,
            "client_order_id": cid, "filled_qty": filled, "data": data}


def cancel_gate(order_id: int | str | None = None, *,
                client_order_id: str | None = None,
                ) -> tuple[bool, str, dict[str, Any]]:
    """İptalin MİNİMAL kapısı (P0-3) — emir ön-kontrolleri BURADA YOK.

    İptal yeni risk üretmez, riski AZALTIR. Bu yüzden LIVE+ARMED, insan onayı,
    kill-switch/HALT, fat-finger, whitelist, tutar/adet, fiyat collar, hız
    limiti, seans, çift emir ve mutabakat kontrolleri iptali ENGELLEMEZ.
    Gerekli olan yalnızca üç şeydir:

    1) yetki/kimlik — insan canlı-emir kilidi (``order_gate.insan_kilidi``) açık
       ve imzalı isteği atacak borsa anahtarı yapılandırılmış,
    2) emir kimliği — orderId veya clientOrderId dolu ve biçimsel olarak geçerli,
    3) borsa bağlantısı — imzalı POST (yanıt yoksa UNKNOWN döner, emir kaybolmaz).

    Sembol/miktar/fiyat GEREKMEZ: iptal edilecek emrin uydurma parametreleri
    üretilmez (eski kod ``BTC_TRY``/qty=1/price=1 sahte emriyle guard çağırıyordu).
    """
    cid = str(client_order_id or "").strip()
    oid: int | None = None
    if order_id not in (None, ""):
        try:
            oid = int(str(order_id).strip())
        except (TypeError, ValueError):
            return False, "invalid_order_id", {"reason": "orderId sayısal değil"}
        if oid <= 0:
            return False, "invalid_order_id", {"reason": "orderId pozitif değil"}
    if oid is None and not cid:
        return False, "invalid_order_id", {"reason": "orderId/clientOrderId yok"}
    if cid and any(ch.isspace() for ch in cid):
        return False, "invalid_order_id", {"reason": "clientOrderId boşluk içeriyor"}
    # Paper-only kilidi iptal için de geçerli: iptal, kill-switch'i AŞAR ama
    # gerçek para yetkisi olmayan bir kurulumda ağa çıkmaz. Kullanıcı onaylı
    # tek emir bağlamı (HMAC'li consent) de yetki/kimlik sayılır — aksi halde
    # onayla gönderilmiş emir paper modda iptal edilemezdi.
    try:
        from ui import order_gate as _og

        if not (_og.insan_kilidi() or _og.user_order_context()):
            return False, "paper_only", {}
    except Exception:
        return False, "paper_only", {}
    try:
        from ui import binance_tr_bot as b

        if not b.configured():
            return False, "exchange_unavailable", {}
    except Exception:
        return False, "exchange_unavailable", {}
    return True, "cancel_ok", {"order_id": oid, "client_order_id": cid}


def cancel(order_id: int | str | None = None, *, client_order_id: str | None = None,
           symbol: str = "", reason: str = "manual") -> dict[str, Any]:
    """ACİL DURUM İPTALİ — kendi minimal kapısından geçer (P0-3).

    Eskiden burada ``guard_order("BTC_TRY", "SELL", 1, 1, ...)`` gibi SAHTE bir
    emirle tam P0 kontrolü çalıştırılıyordu; kill-switch/HALT aktifken ya da
    LIVE+ARMED kapalıyken iptal de RED alıyordu — yani en çok iptal gereken
    anda iptal imkânsızdı. Artık iptal risk AZALTAN işlem olarak yalnızca
    ``cancel_gate`` kontrolünden geçer; YENİ emir gönderimi (``submit`` /
    ``send_payload``) hâlâ tam P0 kontrolüne tabidir.
    """
    from ui import order_integrity as oi

    ok, code, detail = cancel_gate(order_id, client_order_id=client_order_id)
    if not ok:
        # HARD RULE: emir ID'leri log/denetim içine konmaz — yalnızca neden.
        _log.warning("İPTAL REDDEDİLDİ: %s (%s)", code, detail.get("reason", ""))
        _audit(code, {"symbol": str(symbol or ""), "source": "cancel"})
        _cancel_audit("REJECTED", {"reason_code": code, "symbol": str(symbol or "")})
        return {"ok": False, "status": "REJECTED", "reason_code": code}

    payload: dict[str, Any] = {}
    if detail.get("order_id") is not None:
        payload["orderId"] = detail["order_id"]
    if detail.get("client_order_id"):
        # Binance TR iptal parametresi: orderId | clientId (resmi apidocs).
        # newClientOrderId yalnızca YENİ emirde kullanılır.
        payload["clientId"] = detail["client_order_id"]
    from ui import binance_tr_bot as b

    _cancel_audit("REQUESTED", {"reason_code": reason, "symbol": str(symbol or "")})
    # gateway_approved=True: order_gate.guard'ın kill-switch/HALT dalı iptali
    # engellemesin. is_cancel=True: saat bloğu / 429-HALT / -1021 retry'ı da
    # iptali durdurmasın (P0-5). Paper-only kilidi cancel_gate içinde korunur.
    success, data = b._request(CANCEL_PATH, payload, signed=True, method="POST",
                               gateway_approved=True, is_cancel=True)
    not_sent = (not success and isinstance(data, dict) and data.get("sent") is False)
    if not_sent:
        # İstek AĞA HİÇ ÇIKMADI — "belki iptal oldu" (UNKNOWN) yanlış olurdu.
        status = "NOT_SENT"
        reason_code = "not_sent"
        _log.warning("İPTAL GÖNDERİLMEDİ (not_sent): %s",
                     str(data.get("msg") or "")[:120])
    else:
        status = "CANCELLED" if success else "UNKNOWN"
        reason_code = reason
    oi.record(detail.get("client_order_id") or str(detail.get("order_id") or "cancel"),
              status, {"reason_code": reason_code})
    # P0-16 — iptal edilen niyet defterde ``iptal``; bir daha gönderilmez.
    if status == "CANCELLED":
        try:
            from ui import emir_defteri as ed

            hedef = str(detail.get("client_order_id") or "")
            for key, kayit in ed.durumlar().items():
                if hedef and str(kayit.get("client_order_id") or "") == hedef:
                    ed.guncelle(key, "iptal", client_order_id=hedef)
                    break
        except Exception as e:
            try:
                from ui import autonomous_ops as ops

                ops._log(f"İPTAL DEFTER GÜNCELLEME HATA: {e} (sembol={symbol})")
            except Exception:
                pass
    _cancel_audit(status, {"reason_code": reason_code, "symbol": str(symbol or "")})
    return {"ok": bool(success), "status": status, "reason_code": reason_code,
            "sent": not not_sent, "data": data}


def _tr_venue_request_approved(path: str, payload: dict[str, Any],
                               **_kw: Any) -> tuple[bool, Any]:
    """KAPALI transport: çağıran order_gateway zaten tam kontrol yaptı.

    Yalnızca repo içinden `request_fn=` olarak verilir. Ham/dış kullanım
    için kısıtlı `tr_venue_request` kullanın.
    """
    from ui import binance_tr_bot as b

    return b._request(path, payload, signed=True, method="POST",
                      gateway_approved=True)


def tr_venue_request(path: str, payload: dict[str, Any],
                     **_kw: Any) -> tuple[bool, Any]:
    """Kısıtlı transport: yalnızca ORDER_PATH + tam kapı yeniden kontrolü.

    Ham/dış caller'lar için: keyfi path yok (/withdraw vb.), kill-switch/HALT
    yeniden kontrol, `order_gate.guard`. Tam P0 kontrolü `order_gateway.send_payload`
    kullanın; iptal `order_gateway.cancel`. Shipped order-gateway iç sendeler
    onaylı `_tr_venue_request_approved` kullanır.
    """
    p = str(path or "").strip()
    if p != ORDER_PATH:
        return False, {"ok": False, "reason": "path_not_allowed",
                       "msg": "path_not_allowed"}
    try:
        from ui import order_gate as _og

        trip = _og.trip_reason() or ""
        if trip:
            return False, {"ok": False, "reason": trip, "msg": trip}
        ok, why = _og.guard("POST", p)
        if not ok:
            return False, {"ok": False, "reason": why, "msg": why}
    except Exception as exc:
        return False, {"ok": False, "reason": "fail_closed",
                       "msg": type(exc).__name__}
    from ui import binance_tr_bot as b

    return b._request(p, payload if isinstance(payload, dict) else {},
                      signed=True, method="POST", gateway_approved=True)


def _defterli_gonder(payload: dict[str, Any], *, path: str,
                     request_fn: Any, sym: str, taraf: str, qty: float,
                     price: float | None, strategy: str,
                     bar_time: Any = None) -> tuple[bool, Any]:
    """P0-16 — AĞA ÇIKAN TEK NOKTA: kalıcı niyet defteri + TEK deneme.

    Körlemesine retry YOK: aynı niyet ikinci kez gelirse ağa çıkılmaz
    (``duplicate_intent``); sonuç belirsizse (timeout/5xx/bağlantı) defterde
    ``bilinmiyor`` kalır ve ``ui.emir_defteri.mutabakat`` borsaya sorar.
    Defter yazılamıyorsa FAIL-CLOSED: emir çıkmaz.
    """
    from ui import emir_defteri as ed

    ok, sonuc = ed.gonder(payload=payload, sym=sym, taraf=taraf, qty=qty,
                          price=price, strategy=strategy,
                          request_fn=request_fn, path=path, bar_time=bar_time)
    if not ok and isinstance(sonuc, dict):
        if sonuc.get("msg") == "idempotency_defteri_yazilamadi":
            _audit("idempotency_defteri_yazilamadi",
                   {"symbol": str(sym), "reason": str(sonuc.get("reason") or ""),
                    "source": str(strategy)})
        elif sonuc.get("duplicate"):
            if sonuc.get("reason_code") == "client_order_id_cakismasi":
                _audit("client_order_id_cakismasi",
                       {"symbol": str(sym),
                        "state": str(sonuc.get("state") or ""),
                        "client_order_id": str(sonuc.get("client_order_id") or ""),
                        "source": str(strategy)})
            else:
                _audit("duplicate_intent",
                       {"symbol": str(sym), "state": str(sonuc.get("state") or ""),
                        "client_order_id": str(sonuc.get("client_order_id") or ""),
                        "source": str(strategy)})
        elif sonuc.get("unknown"):
            _audit("unknown_result",
                   {"symbol": str(sym),
                    "client_order_id": str(sonuc.get("client_order_id") or ""),
                    "source": str(strategy)})
    return ok, sonuc


def send_payload(
    payload: dict[str, Any],
    *,
    path: str | None = None,
    request_fn: Any = None,
    base_url: str = "",
    strategy: str = "unknown",
    symbol: str = "",
    reference_price: float | None = None,
    reference_age_sec: float | None = None,
    filters: dict[str, Any] | None = None,
    open_orders: list[Any] | None = None,
    user_consent: dict[str, Any] | None = None,
    kapatma: bool | None = None,
    koruma: bool = False,
) -> tuple[bool, Any]:
    """TEK emir gönderme köprüsü — venue AÇIKÇA verilmek ZORUNDA (P0-6).

    Her adapter KENDİ path'ini ve KENDİ istek fonksiyonunu verir; varsayılan
    yoktur. Eksikse istek AĞA ÇIKMADAN `adapter_misconfigured` ile reddedilir
    (Bybit emrinin Binance TR ucuna gitmesi bu kilit sayesinde imkânsızdır).
    Yine de tam P0 kontrolünden (`guard_order`) geçer.
    """
    from ui import order_integrity as oi

    if not path or not callable(request_fn):
        _log.warning("SEND REDDEDİLDİ (adapter_misconfigured): path/request_fn "
                     "verilmedi — borsa yönlendirmesi belirsiz, ağa çıkılmadı")
        _audit("adapter_misconfigured", {"reason": "adapter_misconfigured",
                                         "source": str(strategy)})
        return False, {"code": -1, "msg": "adapter_misconfigured",
                       "sent": False, "venue": str(base_url or "")}

    sym = str(symbol or payload.get("symbol") or "")
    # Yük şeması venue'ya göre değişir (TR: quantity/side=0|1, Bybit: qty/side=Buy|Sell).
    # Gateway yalnız niyet alanlarını okur; şemaya bağımlı DEĞİLDİR.
    qty_raw = payload.get("quantity", payload.get("qty", 0))
    try:
        qty = float(qty_raw or 0)
    except (TypeError, ValueError):
        qty = 0.0
    px = payload.get("price")
    try:
        price = float(px) if px not in (None, "") else None
    except (TypeError, ValueError):
        price = None
    side_raw = payload.get("side", 0)
    if isinstance(side_raw, str):
        side_code = 0 if side_raw.strip().upper() in ("BUY", "AL", "0") else 1
    else:
        side_code = int(side_raw or 0)
    # Binance TR enum: 0=AL, 1=SAT (kullanıcı onayı bu yönü taşır).
    taraf = "BUY" if side_code == 0 else "SELL"
    ok, reason, detail = guard_order(
        sym, taraf, qty, price,
        reference_price=reference_price, reference_age_sec=reference_age_sec,
        source=strategy, filters=filters, open_orders=open_orders,
        user_consent=user_consent, kapatma=kapatma, koruma=koruma,
    )
    intent = oi.intent_id(strategy, sym, payload.get("bar_time", ""), side_code, "default")
    if not ok:
        _audit(reason, detail)
        oi.record(intent, "REJECTED", {"reason_code": reason, "symbol": sym})
        return False, {"code": -1, "msg": reason}
    _mark_arrival()

    # Guard_order zaten TÜM P0 kontrollerini yaptı. Ağ çağrısı ADAPTERİN
    # KENDİ fonksiyonuyla, KENDİ ucuna gider (TR: tr_venue_request, Bybit:
    # BybitExchange._request). Gateway hiçbir venue'yu varsaymaz.
    # P0-16 — tek gönderim noktası: niyet defteri + tek deneme.
    # P0-22 — emir yolunun TAM süresi ölçülür (guard + defter + ağ).
    from ui import gecikme as _gecikme

    with _gecikme.olc(f"emir:{strategy}:{path}") as _olcum:
        _sonuc = _defterli_gonder(payload, path=path, request_fn=request_fn,
                                  sym=sym, taraf=taraf, qty=qty, price=price,
                                  strategy=strategy,
                                  bar_time=payload.get("bar_time"))
        if not _sonuc[0]:
            _olcum.hata()
    return _sonuc


def read_query(path: str, params: dict[str, Any] | None = None,
               *, signed: bool = True) -> tuple[bool, Any]:
    """SALT OKUMA sorguları (emir detayı / işlem geçmişi) — LIVE kilitine bağlı değil."""
    from ui import binance_tr_bot as b

    return b._request(path, params or {}, signed=signed, method="GET")


def status() -> dict[str, Any]:
    d = limits()
    from ui import order_gate as _og

    b = _og.canli_bayraklar(config=d)
    return {
        "live": b["config"]["live"],
        "armed": b["config"]["armed"],
        "env_live_confirm": b["env"]["live_confirm"],
        "env_arm_confirm": b["env"]["live_arm"],
        "gateway_kilidi": b["gateway"],
        "celiskiler": b["celiskiler"],
        "yetki": _og.canli_yetki(),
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
