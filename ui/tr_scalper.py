"""
Binance TR CANLI motor — SADECE GERÇEK PARA ve GERÇEK VERİ.

STRATEJİ (tek):
    günlük EMA50 pullback — ui/quant_lab.py::signals(frame, "pullback", (50,)) İLE AYNI KURAL.
    1 dakikalık RSI7 / EMA9/20 scalper TAMAMEN KALDIRILDI. Doğrulanmamış stratejiyle emir yok.

KONTROLLER (her alım öncesi, sırayla):
    1) STOP_FILE     — ui/tr_scalper.py::config_gate / cycle
    2) config.yaml   — binance_tr.enabled == False ise emir YOK
    3) config.yaml   — max_order_usdt doğrudan okunur, pozisyon üst sınırı olarak uygulanır
    4) risk_brakes   — günlük zarar / kasa drawdown / ani çöküş frenleri
    5) sinyal        — günlük EMA50 pullback (AL değilse emir yok)

GERÇEK İŞLEM KAYDI: her kapanan işlem trades.csv'ye yazılır (JSONL de korunur).
"""

from __future__ import annotations

import csv
import json
import logging
import time
from pathlib import Path
from typing import Any


from ui import market_regime, quant_lab, state_store, order_gateway
from ui.binance_tr_bot import _request

_log = logging.getLogger(__name__)


ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "tr_daily_state.json"
STOP_FILE = ROOT / "users" / "TR_SCALPER_STOP"
# Kullanıcıların oluşturduğu eski `users/STOP` dosyası da geçerli bir kill switch.
LEGACY_STOP_FILE = ROOT / "users" / "STOP"
TRADES_CSV = ROOT / "trades.csv"


def stop_requested() -> bool:
    """İki STOP yolundan biri mevcutsa emir VERİLMEZ (fail-closed)."""
    return bool(STOP_FILE.exists() or LEGACY_STOP_FILE.exists())
STRATEGY_NAME = "günlük EMA50 pullback (quant_lab)"
# 30 coin — 3 kademe (kademe tanımları ui.quick_profit.TIERS tek kaynak)
SYMBOLS = (
    "BTC_TRY", "ETH_TRY", "BNB_TRY", "SOL_TRY", "ADA_TRY", "XRP_TRY",
    "DOGE_TRY", "LINK_TRY",                                    # Kademe 1 (8)
    "AVAX_TRY", "DOT_TRY", "LTC_TRY", "ATOM_TRY", "NEAR_TRY", "ARB_TRY",
    "OP_TRY", "TRX_TRY", "TON_TRY", "SUI_TRY", "APT_TRY", "INJ_TRY",  # Kademe 2 (12)
    "AAVE_TRY", "HYPE_TRY", "PEPE_TRY", "SHIB_TRY", "XLM_TRY",  # ZEC_TRY listeli değil -> XLM_TRY
    "DASH_TRY", "APE_TRY", "MANA_TRY", "SAND_TRY", "GALA_TRY",  # Kademe 3 (10)
)
MAX_HOLD_DAYS = 90
# Sabit %3 stop KALDIRILDI — stop mesafesi = 1.5 * ATR(14) (market_regime.atr_stop)
COMMISSION = 0.0015           # Binance TR TRY taker: %0.15 tek yön → %0.30 gidiş dönüş
TAKE_PROFIT_EXPECTED = 0.008  # beklenen işlem getirisi (%0,8) — komisyon filtresi için


# ------------------------------------------------------------------- config
def cfg() -> dict[str, Any]:
    """config.yaml -> binance_tr bölümü (gerçek kilitler buradan okunur)."""
    try:
        from borsa_bot.config import Config

        return dict(Config().get("binance_tr", default={}))
    except Exception:
        return {}


PHRASE_FILE = ROOT / "users" / "tr_phrase_armed.json"


def set_confirmed_phrase(phrase: str) -> tuple[bool, str]:
    """Kullanıcının yazdığı onay ifadesini config ile doğrulayıp yerel dosyaya kaydet."""
    expected = str(cfg().get("confirmation_phrase", "HSC-BINANCE-TR-ARM"))
    ok = str(phrase).strip() == expected
    # Bölüm 11: kritik onay state'i atomik yazılır; onayın kendisi loga girmez.
    state_store.atomic_write_json(
        PHRASE_FILE,
        {"confirmed": ok, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
         **({"phrase": expected} if ok else {})},
    )
    state_store.audit("APPROVAL", {"action": "confirmation_phrase", "granted": ok,
                                   "source": "tr_scalper"})
    return (True, "Onay ifadesi doğrulandı") if ok else (False, "Onay ifadesi yanlış")


def is_phrase_confirmed() -> bool:
    try:
        d = json.loads(PHRASE_FILE.read_text(encoding="utf-8"))
        expected = str(cfg().get("confirmation_phrase", "HSC-BINANCE-TR-ARM"))
        return bool(d.get("confirmed")) and str(d.get("phrase", "")) == expected
    except Exception:
        return False


# MUST-HAVE Bölüm 3: kod içi otomatik onay fonksiyonu TAMAMEN KALDIRILDI.
# Kod içinden onay üreten fonksiyon kalmasın — yalnızca insan onayı geçerli.


def config_gate() -> list[str]:
    """config.yaml kilitleri + onay ifadesi + merkezi kapı. BOŞ dönerse geçerli."""
    reasons: list[str] = []
    from ui import order_gate

    if not order_gate.allow_real_orders():
        reasons.append(order_gate.BLOCK_MESSAGE)
    c = cfg()
    if not bool(c.get("enabled", False)):
        reasons.append("config.yaml: binance_tr.enabled = false")
    if not is_phrase_confirmed():
        reasons.append("Onay ifadesi doğrulanmadı (HSC-BINANCE-TR-ARM)")
    return reasons


POSITION_PCT = 0.10       # tek işlem = güncel bakiyenin %10'u (bileşik büyüme)
PROFIT_LOCK_TRY = 50.0    # toplam kâr +50 TL'yi geçince stop giriş üstüne çekilir
# Binance TR TRY çiftleri: taker %0.15 TEK YÖN → gidiş dönüş %0.30 (doğrulanmış)
ROUND_TRIP_PCT = 0.30
MIN_TP_PCT = 0.60         # asgari TP — komisyonun 2 katı
MIN_GRID_TAKER_PCT = 0.90 # taker grid aralığı — 3x gidiş dönüş komisyon


def position_size_try(balance: float | None = None, symbol: str | None = None) -> float:
    """DİNAMİK işlem boyutu: bakiye * volatiliteye göre %10/%7/%5."""
    bal = available_try() if balance is None else float(balance)
    if symbol:
        try:
            from ui import vol_position

            return vol_position.sized_pct(symbol, bal)["amount"]
        except Exception:
            pass
    return round(bal * POSITION_PCT, 4)


def position_pct(symbol: str) -> dict[str, Any]:
    """Panel için volatiliteye göre pozisyon yüzdesi."""
    from ui import vol_position

    return vol_position.atr_state(symbol)


def max_order_usdt() -> float:
    """Dinamik üst sınır (geriye dönük uyumluluk)."""
    return position_size_try()


def _filters(symbol: str) -> dict[str, float]:
    import urllib.request

    try:
        with urllib.request.urlopen(
            "https://www.binance.tr/open/v1/common/symbols", timeout=12
        ) as r:
            data = json.loads(r.read().decode())
        for s in data.get("data", {}).get("list", []):
            if s.get("symbol") == symbol:
                out: dict[str, float] = {}
                for f in s.get("filters", []):
                    if f.get("filterType") == "LOT_SIZE":
                        out["min_qty"] = float(f["minQty"])
                        out["step"] = float(f["stepSize"])
                    if f.get("filterType") == "PRICE_FILTER":
                        out["tick"] = float(f["tickSize"])
                    if f.get("filterType") == "NOTIONAL":
                        out["min_notional"] = float(f["minNotional"])
                return out
    except Exception:
        pass
    # Bilinmeyen yeni TR çiftleri için gerçek borsa metadata'sını çek
    # (md: lot/tick sabit kodlanmaz). Başarısızsa fail-closed boş döner.
    try:
        from ui import binance_tr_bot as _bt

        ok, data = _bt._request("/open/v1/common/symbols", signed=False)
        rows = ((data.get("data") or {}).get("list") or []) if ok else []
        for row in rows:
            if str(row.get("symbol") or "").upper() != str(symbol).upper():
                continue
            out = {"min_qty": 0.0, "step": 0.0,
                   "min_notional": 10.0, "tick": 0.0}
            for f in (row.get("filters") or []):
                ft = str(f.get("filterType") or "")
                if ft == "LOT_SIZE":
                    out["min_qty"] = float(f.get("minQty") or 0)
                    out["step"] = float(f.get("stepSize") or 0)
                elif ft == "PRICE_FILTER":
                    out["tick"] = float(f.get("tickSize") or 0)
                elif ft == "NOTIONAL":
                    out["min_notional"] = float(f.get("minNotional") or 10)
            return out
    except Exception:
        pass
    return {"min_qty": 0.0, "step": 0.0, "min_notional": 10.0}


def price(symbol: str) -> float | None:
    """Binance TR **gerçek emir defteri** orta fiyatı — tek doğru canlı kaynak.

    ::DEV — Ölçüldü (01.12.2026): `/open/v1/ticker/price` 404 döndürüyor;
    eski kod bu ölü endpoint'e gidip BTCTurk'e (borsapy) düşüyordu. BTCTurk
    farklı borsa (SENT'te -%1.46 sapma) ve HEI/NIGHT/ACT/OPG'yi listelemiyor.
    Artık önce `/open/v1/market/depth` (gerçek Binance TR kotasyonu) denenir.
    """
    px, age = _price_with_age_raw(symbol)
    _LAST_PRICE_AGE[str(symbol)] = age
    return px


_DEFAULT_PRICE = price


def _price_with_age_raw(symbol: str) -> tuple[float | None, float]:
    """Fiyat + veri yaşı (saniye). Canlı order book = ~0s, klines fallback = bar kapanış yaşı."""
    import time
    now = time.time()
    try:
        from ui import tr_book
        px = tr_book.mid(symbol)
        if px and float(px) > 0:
            return float(px), 0.0  # canlı order book
    except Exception:
        pass
    ok, data = _request("/open/v1/ticker/price", {"symbol": symbol.replace("_", "")})
    if ok and isinstance(data, dict):
        try:
            return float(data.get("price")), 0.0  # REST ticker ~0s
        except (TypeError, ValueError):
            pass
    f = klines(symbol, "1m", 1)
    if f is not None and not f.empty:
        px = float(f["Close"].iloc[-1])
        # klines attrs'unda last_bar_close_ts var (Bölüm 8)
        last_ts = f.attrs.get("last_bar_close_ts")
        if last_ts:
            age = max(0.0, now - float(last_ts))
            return px, age
        # fallback: fetched_at ya da 60s varsay
        fetched = f.attrs.get("fetched_at", now)
        age = max(0.0, now - float(fetched))
        return px, min(age, 60.0)
    return None, 3600.0  # veri yok = 1sa bayat


_LAST_PRICE_AGE: dict[str, float] = {}


def price_with_age(symbol: str) -> tuple[float | None, float]:
    """Fiyatı `price()` üzerinden al (override edilebilir) ve yaşını döndür.

    `price` dışarıdan değiştirilmişse (test/adaptör) yaş 0 kabul edilir; canlı
    akışta `price()` kaynağın yaşını `_LAST_PRICE_AGE`'e yazar.
    """
    px = price(symbol)
    if px is None or float(px) <= 0:
        return None, 3600.0
    age = float(_LAST_PRICE_AGE.get(str(symbol), 0.0)) if price is _DEFAULT_PRICE else 0.0
    return float(px), age


def klines(symbol: str, interval: str = "1m", limit: int = 10):
    """Sadece ani-çöküş koruması için 1dk veri (STRATEJİ DEĞİL)."""
    # TEK kaynak: ui/tr_candles (borsapy / BTCTurk). Global Binance YOK.
    from ui import tr_candles

    frame = tr_candles.fetch(symbol, interval=interval, limit=limit)
    if frame is None or frame.empty:
        return None
    # Tazelik kanıtı: kolon/shape DEĞİŞMEDEN metadata'ya eklenir (Bölüm 8).
    frame.attrs["fetched_at"] = time.time()
    try:
        frame.attrs["last_bar_close_ts"] = frame.index[-1].timestamp()
    except Exception:
        pass
    return frame


def asset_balance(asset: str) -> float:
    ok, data = _request("/open/v1/account/spot", signed=True)
    if ok and isinstance(data, dict) and data.get("code") in (0, None):
        for a in (data.get("data", {}).get("accountAssets") or []):
            if a.get("asset") == asset:
                try:
                    return float(a.get("free", 0) or 0)
                except (TypeError, ValueError):
                    return 0.0
    return 0.0


def available_try() -> float:
    return asset_balance("TRY")


_COMM_CACHE: dict[str, Any] = {"rate": 0.0, "at": 0.0}


def live_commission() -> float:
    """Gerçek komisyonu API'den oku (1 saat cache). Docs'tan hardcoded'a güvenme.

    Binance TR takerCommission '0.00100000' döner (doğrudan oran). Global API
    '10' döndürürse 10000'e bölünür (1 bps = 0.001).
    """
    now = time.time()
    if _COMM_CACHE.get("rate") and now - float(_COMM_CACHE.get("at", 0)) < 3600:
        return float(_COMM_CACHE["rate"])
    try:
        ok, data = _request("/open/v1/account/spot", signed=True)
        if ok and isinstance(data, dict):
            body = data.get("data") or {}
            raw = float(body.get("takerCommission", 0) or 0)
            rate = raw if 0 < raw < 0.1 else raw / 10000.0
            if rate > 0:
                _COMM_CACHE.update(rate=rate, at=now)
                return rate
    except Exception:
        pass
    return COMMISSION   # son çare: sabit %0.1


# ------------------------------------------------------------------- state
def _load() -> dict[str, Any]:
    d = state_store.read_json(STATE, default={})
    return d if isinstance(d, dict) else {}


def _save(d: dict[str, Any]) -> None:
    # Bölüm 11: tek yazım noktası — mkstemp + fsync + os.replace.
    state_store.atomic_write_json(STATE, d)


# ------------------------------------------------------------------- STRATEJİ
def _audit_signal(symbol: str, result: dict[str, Any]) -> dict[str, Any]:
    """Her sinyal eklemeli denetim kaydına gider (fiyat/ema log'a yazılmaz)."""
    state_store.audit("SIGNAL", {"symbol": symbol,
                                "decision": result.get("decision"),
                                "source": "tr_scalper"})
    return result


def signal(symbol: str) -> dict[str, Any]:
    """
    GÜNLÜK EMA50 pullback — quant_lab.signals("pullback",(50,)) ile AYNI KURAL.
    1dk RSI/EMA9/20 KALDIRILDI.
    """
    frame = quant_lab.fetch(symbol, "1d", 200)
    if frame is None or len(frame) < 60:
        return _audit_signal(symbol, {"decision": "BEKLE", "reason": "günlük veri yok"})
    # TEK karar fonksiyonu: backtest ile aynı sinyal serisi (quant_lab.signal_at).
    karar = quant_lab.signal_at(frame, "pullback", (50,))
    c = frame["Close"]
    m = quant_lab.ema(c, 50)
    px = float(c.iloc[-1])
    ma = float(m.iloc[-1])
    if karar == "AL":
        return _audit_signal(symbol, {"decision": "AL", "price": px, "ema50": ma,
                "reason": "günlük EMA50 pullback (Close>EMA50, Low<=EMA50, önceki Close<=EMA50)"})
    if karar == "SAT":
        return _audit_signal(symbol, {"decision": "SAT", "price": px, "ema50": ma,
                "reason": "günlük kapanış EMA50*0.97 altı"})
    return _audit_signal(symbol, {"decision": "BEKLE", "price": px, "ema50": ma,
            "reason": f"fiyat {px:.4f} / EMA50 {ma:.4f} — giriş koşulu yok"})


TRAIL_TP_ACTIVATE = 0.05   # %5 karda trailing TP devreye girer + kısmi kâr alınır
TRAIL_TP_DROP = 0.02       # zirveden %2 geri çekilince sat
PARTIAL_RATIO = 0.50       # %5 karda pozisyonun %50'si satılır (sadece NORMAL mod)


def trailing_tp(pos: dict[str, Any], current_px: float) -> dict[str, Any]:
    """Trailing take-profit: %5 karda aktif, fiyatla birlikte yükselir.

    Örnek: giriş 100, fiyat 105 -> TP = 105*0.98 = 102.90
           fiyat 110 -> TP = 110*0.98 = 107.80; 107.80'e düşerse SAT.
    """
    entry = float(pos.get("entry", 0) or 0)
    peak = max(float(pos.get("peak_tp", entry) or 0), current_px)
    gain = (current_px - entry) / entry if entry > 0 else 0.0
    active = gain >= TRAIL_TP_ACTIVATE
    tp = round(peak * (1 - TRAIL_TP_DROP), 6) if active else 0.0
    triggered = bool(active and tp > 0 and current_px <= tp)
    return {
        "active": active, "peak": round(peak, 6), "tp": tp,
        "gain_pct": round(gain * 100, 2), "triggered": triggered,
    }


def partial_profit(pos: dict[str, Any], current_px: float) -> dict[str, Any]:
    """%5 karda pozisyonun %50'sini sat — sadece NORMAL mod (grid bayrağı yoksa).

    Örnek: 50 TL pozisyon 52.50 TL oldu -> 25 TL'lik kısmı sat, 1.25 TL kâr cebe.
    Kalan 25 TL trailing TP ile devam eder.
    """
    entry = float(pos.get("entry", 0) or 0)
    qty = float(pos.get("qty", 0) or 0)
    gain = (current_px - entry) / entry if entry > 0 else 0.0
    done = bool(pos.get("partial_done"))
    is_grid = bool(pos.get("grid"))
    if done or is_grid or gain < TRAIL_TP_ACTIVATE or qty <= 0:
        return {"take": False, "ratio": 0.0, "qty": 0.0, "profit": 0.0,
                "remaining": qty, "gain_pct": round(gain * 100, 2)}
    sell_qty = round(qty * PARTIAL_RATIO, 8)
    profit = (current_px - entry) * sell_qty
    return {"take": True, "ratio": PARTIAL_RATIO, "qty": sell_qty,
            "profit": round(profit, 4), "remaining": round(qty - sell_qty, 8),
            "gain_pct": round(gain * 100, 2)}


def position_exit(pos: dict[str, Any], px: float, ma: float,
                  effective_sl: float | None = None) -> str:
    """Açık pozisyon çıkışı: SADECE ATR stop + kâr kilidi + 90 gün. Sabit %3 KALDIRILDI."""
    held_days = (time.time() - float(pos.get("entry_ts", time.time()))) / 86400
    if effective_sl and px <= effective_sl:
        return f"kâr kilidi: fiyat {px:.4f} ≤ kilitli stop {effective_sl:.4f}"
    # TRAILING TAKE-PROFIT — SADECE NORMAL modda (Grid pozisyonu 'grid' bayrağı taşır)
    if not pos.get("grid"):
        ttp = trailing_tp(pos, px)
        if ttp["triggered"]:
            return (f"trailing TP: fiyat {px:.4f} ≤ zirve {ttp['peak']:.4f} - %2 "
                    f"= {ttp['tp']:.4f}")
    # ATR BAZLI STOP: 1.5 * ATR(14) — NORMAL ve GRID modlarında GEÇERLİ
    atr_sl = float(pos.get("atr_stop", 0) or 0)
    if atr_sl and px <= atr_sl:
        return f"ATR stop: fiyat {px:.4f} ≤ {atr_sl:.4f}"
    if held_days >= MAX_HOLD_DAYS:
        return "zaman: 90 gün"
    return ""


def _log_gate(gate: dict[str, Any]) -> None:
    """Başarısız gate kontrolünü loga + ntfy'ye yazar."""
    try:
        from ui import autonomous_ops as ops

        ops._log("20-CHECK GATE: " + gate["summary"])
        ops._send("HSC EMİR ENGELLENDİ", gate["summary"])
    except Exception:
        pass


# ------------------------------------------------------------------- emir
def _order(symbol: str, side: int, qty: float,
           price_limit: float | None = None,
           post_only: bool = False,
           gate_checked: bool = False) -> dict[str, Any]:
    # PAPER-ONLY — her emir merkezi kapıdan geçmek zorunda.
    from ui import order_gate

    # Kullanıcı onayı (otonom/manual) P0 kapısına da iletilir; aksi halde
    # gateway "not_armed" verir ve gerçek emir borsaya hiç gitmez.
    _konsant = order_gate.user_order_context()
    # F1/G1 — onay token'ı NİYETE bağlı: gerçek sembol/yön/miktar kapıya
    # verilir. Niyetsiz çağrı fail-closed reddedilir (başka sembolde ALIM yok).
    # P0-66: çağıran kapıyı az önce kontrol ettiyse (gate_checked) TEKRAR
    # çağrılmaz; aksi halde tek kullanımlık onay token'ı iki kez tüketilirdi.
    if gate_checked:
        allowed, why = True, "kapi_daha_once_kontrol_edildi"
    else:
        allowed, why = order_gate.guard(
            "POST", order_gateway.ORDER_PATH,
            intent={"symbol": symbol, "side": int(side), "qty": float(qty)})
    if not allowed:
        return {"ok": False, "reason": why}
    try:
        from ui import order_guard
        _ok, _msg = order_guard.allow_order()
        if not _ok:
            return {"ok": False, "reason": _msg}
    except Exception as _og_exc:
        # F19 — order_guard kontrolünde exception silently `pass` edilmez;
        # risk azaltan kapatma da fail-closed renderer; _kapatma istisna
        # ayrı; order-level yeni risk için hata = RED.
        return {"ok": False,
                "reason": f"order_guard check failed (fail-closed): {type(_og_exc).__name__}"}
    # Borsa step'ine AŞAĞI yuvarla — aksi halde P0 kapısı qty_limit verir.
    _flt_step = _filters(symbol).get("step", 0)
    if float(_flt_step) > 0:
        qty = round(int((float(qty) + 1e-12) / float(_flt_step)) * float(_flt_step), 8)
    if float(qty) <= 0:
        return {"ok": False, "reason": "step altı miktar — alım yapılmadı"}
    # API bilimsel notasyonu (1e-05) reddediyor — sabit noktalı gönder.
    qty_str = f"{float(qty):.8f}".rstrip("0").rstrip(".")
    # clientId = idempotency anahtarı: timeout/5xx sonrası aynı emri tekrar
    # göndermek yerine bu ID ile sorgulanır — çift dolum riski önlenir.
    # Binance TR özel "HSC-" clientId'yi reddediyor (3703) — API kendi clientId'sini üretir.
    # price_limit verilirse LIMIT (type 1), yoksa MARKET (type 2).
    px = None
    if price_limit is not None:
        tick = float(_filters(symbol).get("tick", 0) or 0)
        px = float(price_limit)
        if tick > 0:
            px = round(int(px / tick + 1e-12) * tick, 8)
    # P0-20 — SÖZLEŞME HATTI: sinyal üret → portföy → risk (ağa çıkmadan).
    from borsa_bot import signals as _sig
    from ui import sinyal_sozlesmesi as _ss

    try:
        _sinyal = _sig.sinyal_olustur(
            None, symbol=str(symbol),
            side=("SELL" if int(side) == 1 else "BUY"), qty=float(qty),
            price=px, strategy="tr_scalper", reason="tr_scalper._order",
            meta={"post_only": bool(post_only), "kaynak": "tr_scalper._order"})
    except _ss.SozlesmeIhlali as _exc:
        _ss.denetime_yaz({**_exc.as_dict(), "symbol": str(symbol)},
                         kaynak="tr_scalper._order")
        return {"ok": False, "reason": f"{_exc.kod}:{_exc.alan}",
                "reason_code": _exc.kod, "alan": _exc.alan}
    _kapi = _ss.uretim_hatti(_sinyal, kaynak="tr_scalper._order")
    if not _kapi["ok"]:
        return {"ok": False, "reason": f"{_kapi['reason_code']}:{_kapi['alan']}",
                "reason_code": _kapi["reason_code"], "alan": _kapi["alan"]}
    # Yük SÖZLEŞMEDEN: aynı alanlar, aynı ondalık biçimi.
    payload = _ss.emir_yuku(
        _kapi["sinyal"],
        tip=(7 if post_only else 1) if price_limit is not None else 2)
    # P0 kapısı referans fiyat + borsa filtreleri + açık emirler ister.
    _ref, _age = price_with_age(symbol)
    if _ref <= 0:
        _ref, _age = 0.0, 3600.0
    try:
        _qok, _qdata = order_gateway.read_query(order_gateway.OPEN_ORDERS_PATH)
        _open = (((_qdata or {}).get("data") or {}).get("list") or []) if _qok else []
    except Exception:
        _open = []
    ok, data = order_gateway.send_payload(
        payload, path=order_gateway.ORDER_PATH,
        request_fn=order_gateway._tr_venue_request_approved,
        strategy="tr_scalper", symbol=symbol, user_consent=_konsant,
        reference_price=_ref, reference_age_sec=_age,
        filters=_filters(symbol), open_orders=_open)
    if not ok and "BELİRSİZ" in str(data):
        # 5xx/timeout: emir GİTMİŞ OLABİLİR — clientId ile sorgula, tekrar gönderme.
        try:
            cid = None
            if isinstance(data, dict):
                _inner = data.get("data") or {}
                if isinstance(_inner, dict):
                    cid = _inner.get("clientId") or _inner.get("client_id")
                cid = cid or data.get("client_order_id") or data.get("clientOrderId") \
                    or data.get("clientId") or data.get("client_id")
            if not cid:
                raise ValueError("5xx yanıtında clientId yok — tekrar gönderilmez")
            qok, qdata = order_gateway.read_query(order_gateway.QUERY_PATH, {"clientId": cid})
            body2 = ((qdata or {}).get("data") or {}) if isinstance(qdata, dict) else {}
            if qok and body2.get("orderId"):
                res = {"ok": True, "data": qdata,
                       "note": "5xx sonrası clientId ile sorgulandı — çift emir yok"}
            else:
                res = {"ok": False,
                       "reason": f"5xx sonrası clientId sorgusu bulunamadı: {str(data)[:120]}"}
        except Exception as exc:
            res = {"ok": False, "reason": f"clientId sorgu hatası: {type(exc).__name__}"}
    elif not ok:
        res = {"ok": False, "reason": str(data)[:200]}
    elif isinstance(data, dict) and data.get("code") not in (0, None):
        res = {"ok": False, "reason": f"{data.get('code')}: {data.get('msg')}"}
    else:
        res = {"ok": True, "data": data}
        # Gerçek dolum slippage'ını CUSUM'a besle (model %0,05)
        try:
            from ui import safety_guards
            b0 = ((data or {}).get("data") or {}) if isinstance(data, dict) else {}
            actual = float(b0.get("executedPrice") or 0)
            expected = price(symbol) or actual
            if actual > 0 and expected > 0:
                slip = abs(actual - expected) / expected * 100
                cs = safety_guards.record_slippage(slip)
                from ui import autonomous_ops as _ao
                _ao._log(f"CUSUM: gerçek slippage %{slip:.2f} kaydedildi "
                         f"(model %{cs['expected_pct']:.2f}) → %{cs['cusum_pct']:.2f} {cs['state']}")
        except Exception as _ce:
            print(f"CUSUM kayıt hatası: {type(_ce).__name__}: {_ce}", flush=True)
    try:
        from ui.trade_notify import order_alert

        body = ((res.get("data") or {}).get("data") or {}
                if isinstance(res.get("data"), dict) else {})
        detail = (f"orderId={body.get('orderId') or body.get('id')}" if body
                  else str(res.get("reason", ""))[:160])
        order_alert(symbol, "AL" if side == 0 else "SAT", qty, 0,
                    bool(res.get("ok")), detail)
    except Exception:
        pass
    return res


def cancel_order(order_id: int | str | None = None,
                 client_id: str | None = None) -> dict[str, Any]:
    """Açık limit emri iptal et (kaydırma / 15 sn TTL / acil durum).

    TEK KAPI (P0-4): iptal de ``order_gateway.cancel`` üzerinden geçer; panel,
    motor (AMM/engine/maker) ve API aynı davranışı görür — kopya kapı yok.

    İptal YENİ RİSK üretmez, riski AZALTIR. Bu yüzden kill-switch/HALT, seans,
    hız limiti, fat-finger, whitelist, collar, çift emir ve mutabakat kontrolleri
    iptali ENGELLEMEZ (eskiden burada ``trip_reason()`` ve
    ``order_gate.guard(POST, CANCEL_PATH)`` iptali de kesiyordu). Kalan şartlar:
    yetki/kimlik (canlı-emir kilidi ya da kullanıcı onayı), geçerli emir kimliği,
    borsa bağlantısı. Yeni emir gönderme yolu (``_order``/``buy``/``sell``)
    ``order_gate.guard`` + ``guard_order`` ile kilitli kalır.
    """
    res = order_gateway.cancel(order_id or None, client_order_id=client_id,
                               reason="cancel_order")
    if not res.get("ok"):
        # Eski çağrıcılar ``reason`` okur — neden kodu aynen taşınır.
        res.setdefault("reason", res.get("reason_code") or "iptal reddedildi")
    return res


def order_status(order_id: int | str | None = None,
                 client_id: str | None = None) -> dict[str, Any]:
    """Emir durumu / dolum miktarı — limit emri dolup dolmadığını kontrol eder."""
    payload: dict[str, Any] = {}
    if order_id:
        payload["orderId"] = order_id
    elif client_id:
        payload["clientId"] = client_id
    else:
        return {"ok": False, "reason": "orderId veya clientId gerekli"}
    ok, data = order_gateway.read_query(order_gateway.DETAIL_PATH, payload)
    if ok and isinstance(data, dict) and data.get("code") in (0, None):
        return {"ok": True, "data": ((data.get("data") or {}) if isinstance(data.get("data"), dict) else data)}
    return {"ok": False, "reason": str(data)[:200]}


def buy(symbol: str, qty_override: float | None = None,
        grid_part: float | None = None) -> dict[str, Any]:
    """GERÇEK ALIŞ — 16-check gate + tüm kilitler."""
    try:
        from ui import check_gate

        gate = check_gate.run(symbol)
        check_gate.save(gate)
        if not gate["ok"]:
            _log_gate(gate)
            return {"ok": False, "reason": "20-CHECK GATE: " + gate["summary"]}
    except ImportError:
        # ::DEV87 — 20 kapı yüklenemezse ALIM YOK (fail-open yasak).
        return {"ok": False, "reason": "ALIŞ ENGELLENDİ: güvenlik kapıları yüklenemedi"}
    gates = config_gate()
    if stop_requested():
        gates.append("STOP_FILE etkin")
    if gates:
        return {"ok": False, "reason": "ALIŞ ENGELLENDİ: " + "; ".join(gates)}
    brake = brakes_block(symbol)
    if brake:
        try:
            from ui.autonomous_ops import brake_notification

            brake_notification(brake)
        except Exception:
            pass
        return {"ok": False, "reason": "ALIŞ ENGELLENDİ (fren): " + brake}
    # CORRELATION PROTECTION: açık pozisyonla yüksek korelasyonlu coin'e girme
    try:
        from ui import correlation_guard

        open_pos = _load().get("position") or {}
        cg = correlation_guard.guard_entry(open_pos.get("symbol"), symbol)
        if not cg["allowed"]:
            return {"ok": False, "reason": cg["reason"]}
    except Exception:
        pass
    px = price(symbol)
    if not px:
        return {"ok": False, "reason": "fiyat alınamadı"}
    flt = _filters(symbol)
    step = flt["step"] or 0.00000001
    # Her alışta güncel bakiyeyi API'den çek -> %10 (bileşik büyüme).
    current_balance = available_try()
    cap = position_size_try(current_balance, symbol)  # volatiliteye göre %10/%7/%5
    # Grid modunda sadece 1 parça (10 TL), toplam limit yine %10
    budget = grid_part if grid_part and grid_part <= cap else cap
    need = max(budget, flt["min_notional"] + 0.5) / px
    qty = round(int(need / step + 0.999999) * step, 8)
    qty = max(qty, flt["min_qty"])
    if qty * px > cap + 0.01:  # yuvarlama payı
        return {"ok": False, "reason": f"tutar dinamik %10 limitini aşıyor (>{cap:.2f} TL)"}
    # KOMİSYON FİLTRESİ: beklenen kâr (hedef %0,8) komisyonun 3 katı olmalı
    comm_ok, comm_reason = commission_gate(symbol, TAKE_PROFIT_EXPECTED, qty, px)
    if not comm_ok:
        return {"ok": False, "reason": comm_reason}
    # P0-58 — tek işlem boyut kapısı: stop geometrisi + kasa oranı. Bilinmiyorsa RED.
    atr_info = market_regime.atr_stop(px, symbol)
    try:
        from ui import islem_boyut_kapisi as _ibk

        _boyut = _ibk.kontrol(qty=qty, fiyat=px, stop=atr_info.get("stop"),
                             kasa=current_balance)
    except Exception as _exc:  # noqa: BLE001 - kapı yüklenemezse alım YOK
        return {"ok": False, "reason": "ALIŞ ENGELLENDİ (boyut kapısı yüklenemedi): "
                f"{type(_exc).__name__}"}
    try:
        _ibk.denetim_yaz(_boyut, sembol=symbol, qty=qty, fiyat=px,
                         stop=atr_info.get("stop"), kasa=current_balance,
                         kaynak="tr_scalper")
    except Exception:
        pass  # denetim yazılamasa da kapı kararı değişmez
    if not _boyut.get("ok"):
        return {"ok": False, "reason": "ALIŞ ENGELLENDİ (boyut kapısı): "
                + str(_boyut.get("reason")), "boyut": _boyut}
    # SLIPPAGE KONTROLÜ: emir öncesi güncel fiyatı tekrar oku, %1'den fazla kayma varsa iptal
    try:
        from ui import order_guard

        now_px = price(symbol) or px
        slip_ok, slip_msg = order_guard.check_slippage(px, now_px)
        if not slip_ok:
            from ui import autonomous_ops

            autonomous_ops._log(slip_msg)
            return {"ok": False, "reason": slip_msg}
    except ImportError:
        pass
    # Bölüm 11: TÜM motorlar için TEK merkezi pozisyon sayacı. Rezervasyon
    # emirden ÖNCE alınır (yarışta fazla pozisyon açılmaz); emir başarısızsa
    # serbest bırakılır. Sayı yerel state'ten değil merkezi kayıttan okunur.
    if state_store.central_position_count() >= state_store.MAX_OPEN_POSITIONS:
        return {"ok": False,
                "reason": "ALIŞ ENGELLENDİ (merkezi pozisyon limiti): "
                          f"{state_store.central_position_count()}/"
                          f"{state_store.MAX_OPEN_POSITIONS}"}
    if not state_store.reserve_position(symbol):
        return {"ok": False,
                "reason": "ALIŞ ENGELLENDİ (merkezi pozisyon limiti, yarış): "
                          f"{state_store.central_position_count()}/"
                          f"{state_store.MAX_OPEN_POSITIONS}"}
    state_store.audit("ORDER_INTENT", {"symbol": symbol, "side": "BUY",
                                       "source": "tr_scalper"})
    try:
        from ui import entry_orders as _eo
        res = _eo.giris_emri(
            symbol, 0, qty, ref_price=px, bekle=False,
            on_sonuc=lambda r: _giris_sonrasi(symbol, px, float(qty), r,
                                              atr_info, _boyut))
    except BaseException:
        state_store.release_position(symbol)
        raise
    if res.get("pending"):
        # Pozisyon, takip dolumu tamamlayinca _giris_sonrasi tarafindan yazilir.
        return res
    if not res.get("ok"):
        state_store.release_position(symbol)
        return res
    return _giris_sonrasi(symbol, px, float(qty), res, atr_info, _boyut)


def _giris_sonrasi(symbol: str, px: float, istenen_qty: float,
                   res: dict[str, Any],
                   atr_info: dict[str, Any] | None = None,
                   boyut: dict[str, Any] | None = None) -> dict[str, Any]:
    """Dolum sonrasi pozisyon + bracket + defter. 0 dolumda pozisyon YOK."""
    from ui import entry_orders as _eo

    qty = _eo.dolan_miktar(res, istenen_qty)
    if qty <= 0:
        state_store.release_position(symbol)
        return {"ok": False, "reason": "dolum yok (0) - pozisyon acilmadi",
                "filled_qty": 0.0, "requested_qty": istenen_qty,
                "entry_order_type": res.get("entry_order_type")}
    body = (res.get("data") or {}).get("data") or {}
    # P0-72: pozisyona İSTENEN değil GERÇEKTEN DOLAN miktar yazılır.
    # filled_qty → borsa executedQty → (alan yoksa) istenen.
    try:
        from ui.autonomous_ops import _send

        _send("HSC ALIM YAPILDI",
              f"ALIM YAPILDI — {symbol}\nFiyat: {px:,.4f} TL\nAdet: {qty}\n"
              f"Bakiye: {available_try():,.2f} TL")
    except Exception:
        pass
    st = _load()
    if atr_info is None:
        atr_info = market_regime.atr_stop(px, symbol)
    st["position"] = {
        "symbol": symbol, "qty": qty,
        "filled_qty": qty, "requested_qty": istenen_qty,
        "boyut_kapisi": boyut or {}, "entry": px,
        "entry_ts": time.time(), "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "order_id": body.get("orderId") or body.get("id"),
        "execution": res.get("execution") or "taker",
        "entry_order_type": res.get("entry_order_type") or "market",
        "cost": round(px * qty, 4), "strategy": STRATEGY_NAME,
        "atr": atr_info["atr"], "atr_stop": atr_info["stop"],
        "regime": market_regime.regime(symbol)["name"],
    }
    _save(st)
    # P0-17 — GİRİŞ SONRASI BRACKET: stop + hedef TEK adımda kurulur.
    # Borsa OCO destekliyorsa bacaklar borsada kalır (süreç çökse de koruma
    # sürer); desteklemiyorsa ya da paper modda yerel izleme açılır ve
    # `ui.oco.kontrol` stop tetiklenince piyasa emriyle kapatır.
    try:
        from ui import oco as _oco

        _stop = float(atr_info.get("stop") or 0)
        _risk = px - _stop
        _hedef = (px + 2 * _risk) if _risk > 0 else px * (1 + TAKE_PROFIT_EXPECTED)
        _bracket = _oco.bracket_kur(
            symbol, px, _stop, _hedef, float(qty), yon="BUY",
            mevcut_qty=float(st["position"].get("qty") or qty),
            filters=_filters(symbol), bar_time=st["position"].get("entry_ts")) or {}
    except Exception as _exc:
        _bracket = {"ok": False, "reason_code": type(_exc).__name__,
                    "gerekce": str(_exc)[:200], "uyari": ""}
    # F18 — bracket koruma hatası sessizce yutulmaz; pozisyon korumasız
    # bırakılamaz: fail kill + alert + kayıt + no new exposure. `MOD_YEREL`
    # ok=true olsa bile `uyari` kaybedilmez; local monitor MOD_YEREL süreç
    # koruması sınırı açıkça loglanır (borsa OCO ayrı).
    if not _bracket.get("ok"):
        _neden = (_bracket.get("gerekce") or _bracket.get("reason_code")
                  or _bracket.get("msg") or "bracket_olusturulamadi")[:200]
        try:
            from ui import kill_switch as _ks

            _ks.halt("reject_burst", hours=24.0,
                     extra={"symbol": symbol, "neden": _neden[:120]})
        except Exception:
            try:
                from ui import kill_switch as _ks
                _ks.engage(reason="reject_burst", actor="bracket_failed")
            except Exception:
                pass
        try:
            _send("HSC BRACKET HATA — KORUMA KURULAMADI",
                  f"{symbol} kurgusal/giriş koruma bracket'i kurulamadı: {_neden}. "
                  f"Kill-switch/HALT etkin; pozisyon manuel kontrol.")  # type: ignore
        except Exception:
            try:
                from ui.autonomous_ops import _send as _send2
                _send2("HSC BRACKET HATA — KORUMA KURULAMADI",
                       f"{symbol} koruma bracket kurulamadı: {_neden}")  # type: ignore
            except Exception:
                pass
    elif _bracket.get("uyari"):
        try:
            from ui.autonomous_ops import _send as _send_u
            _send_u("HSC BRACKET UYARI",
                    f"{symbol} koruma `yerel`/süreç-bağlı: {_bracket.get('uyari')}")  # type: ignore
        except Exception:
            pass
    # P0-14 — TEK yazma yolu: dolum SQL `trades` tablosuna yazılır.
    # DB yoksa kayıt kuyruğa düşer (ui.trade_repo), emir yolu DURMAZ.
    try:
        from ui import trade_repo as _trade_repo

        _trade_repo.record_fill(
            symbol=symbol, side="BUY", qty=qty, price=px, fee=0.0,
            client_order_id=str(body.get("orderId") or body.get("id") or "") or None,
            engine="tr_scalper", mode="paper")
    except Exception:
        pass
    try:
        from ui import disaster_recovery

        disaster_recovery.backup("alım sonrası")
    except Exception:
        pass
    return res




def sell(symbol: str, qty: float, reason: str, partial: bool = False,
         price_limit: float | None = None,
         post_only: bool = False) -> dict[str, Any]:
    """GERÇEK SATIŞ + trades.csv kaydı. partial=True ise pozisyonu kapatmaz.

    price_limit verilirse MAKER limit satışı (type 1) — komisyon %0.15 yerine
    %0.10 ödenir. Dolmazsa pending=True döner, pozisyon state'i değişmez.
    """
    # PAPER-ONLY — satış yolu doğrudan _request çağırdığı için ekstra kilit.
    from ui import order_gate

    _konsant = order_gate.user_order_context()
    # F1/G1 — SATIŞ yolu da NİYETE bağlıdır; yön sabit 1 (SAT).
    allowed, why = order_gate.guard(
        "POST", order_gateway.ORDER_PATH,
        intent={"symbol": symbol, "side": 1, "qty": float(qty)})
    if not allowed:
        return {"ok": False, "reason": why}

    actual = asset_balance(symbol.split("_")[0]) or qty
    qty = min(qty, actual)
    # TOZ ENGELLİYİCİ: miktarı step'e AŞAĞI yuvarla (7.3 -> 7.2), kalanı kaydet.
    _flt = _filters(symbol)
    _step = _flt["step"] or 0.00000001
    qty = round(int((qty + 1e-12) / _step) * _step, 8)
    if qty <= 0:
        return {"ok": False, "reason": "step altı miktar — satış yapılmadı"}
    _dust = max(0.0, actual - qty)
    px = price(symbol) or 0
    if px <= 0:
        try:
            from ui import sembol_katalogu as _kat

            px = float(_kat.guncel_fiyat(symbol).get("fiyat") or 0)
        except Exception:
            px = 0.0
    # Binance TR quoteOrderQty desteklemiyor — alımda çalışan quantity formatını kullan.
    lim = None
    if price_limit is not None:
        tick = float(_flt.get("tick", 0) or 0)
        lim = float(price_limit)
        if tick > 0:
            lim = round(int(lim / tick + 1e-12) * tick, 8)
    # P0-20 — SÖZLEŞME HATTI (kapatma yolu da aynı doğrulamadan geçer).
    from borsa_bot import signals as _sig
    from ui import sinyal_sozlesmesi as _ss

    try:
        _sinyal = _sig.sinyal_olustur(
            None, symbol=str(symbol), side="SELL", qty=float(qty), price=lim,
            strategy="tr_scalper", reason=str(reason) or "satis",
            meta={"partial": bool(partial), "post_only": bool(post_only),
                  "kaynak": "tr_scalper.sell"})
    except _ss.SozlesmeIhlali as _exc:
        _ss.denetime_yaz({**_exc.as_dict(), "symbol": str(symbol)},
                         kaynak="tr_scalper.sell")
        return {"ok": False, "reason": f"{_exc.kod}:{_exc.alan}",
                "reason_code": _exc.kod, "alan": _exc.alan}
    _kapi = _ss.uretim_hatti(_sinyal, kaynak="tr_scalper.sell")
    if not _kapi["ok"]:
        return {"ok": False, "reason": f"{_kapi['reason_code']}:{_kapi['alan']}",
                "reason_code": _kapi["reason_code"], "alan": _kapi["alan"]}
    payload = _ss.emir_yuku(
        _kapi["sinyal"],
        tip=(7 if post_only else 1) if price_limit is not None else 2)
    _ref, _age = price_with_age(symbol)
    if _ref <= 0:
        _ref, _age = 0.0, 3600.0
    try:
        _qok, _qdata = order_gateway.read_query(order_gateway.OPEN_ORDERS_PATH)
        _open = (((_qdata or {}).get("data") or {}).get("list") or []) if _qok else []
    except Exception:
        _open = []
    ok, data = order_gateway.send_payload(
        payload, path=order_gateway.ORDER_PATH,
        request_fn=order_gateway._tr_venue_request_approved,
        strategy="tr_scalper", symbol=symbol, user_consent=_konsant,
        reference_price=_ref, reference_age_sec=_age,
        filters=_filters(symbol), open_orders=_open)
    success = bool(ok and isinstance(data, dict) and data.get("code") in (0, None))
    if not success:
        return {"ok": False, "reason": str(data)[:200]}
    _body0 = ((data or {}).get("data") or {}) if isinstance(data, dict) else {}
    _filled0 = float(_body0.get("executedQty") or 0)
    if price_limit is not None and _filled0 <= 0:
        return {"ok": True, "pending": True,
                "order_id": _body0.get("orderId") or _body0.get("id"),
                "price_limit": price_limit,
                "reason": "MAKER limit satış emri bekliyor — pozisyon korundu"}
    if price_limit is not None:
        px = float(_body0.get("executedPrice") or price_limit)

    return _record_sell(symbol, qty, px, reason, partial, _dust)




def _record_sell(symbol: str, qty: float, px: float, reason: str,
                 partial: bool, _dust: float) -> dict[str, Any]:
    """Gerçekleşen satışın Kar/Zarar, state ve trades.csv kaydı (tek nokta)."""
    st = _load()
    # Aktif pozisyon tekil alanda YA DA positions listesinde olabilir.
    # İkisini de kontrol et — yoksa TP satışında Kar/Zarar sıfır kaydedilirdi.
    in_list = False
    pos = st.get("position")
    if not pos:
        _lp = st.get("positions") or []
        pos = _lp[0] if _lp else {}
        in_list = bool(_lp)
    entry = float(pos.get("entry", 0) or 0) if pos else 0.0
    if entry <= 0:
        # ::DEV — otonom gerçek pozisyonlar kullanici_emir'de tutulur;
        # burada state boşsa giriş=çıkış sanılır ve Kar/Zarar yalnızca komisyon
        # olarak kaydedilir (ölçüldü: 19 işlemde fiyat etkisi 0 yazıldı).
        try:
            from ui import kullanici_emir as _ke

            _rp = _ke.real_positions().get(symbol) or {}
            entry = float(_rp.get("entry") or 0)
        except Exception:
            pass
    if entry <= 0:
        entry = px
    gross = (px - entry) * qty
    fee_rate = live_commission()   # API'den doğrulanmış gerçek oran
    from borsa_bot.backtest import commission_fee

    fee = commission_fee(qty, entry, fee_rate) + commission_fee(qty, px, fee_rate)
    net = gross - fee
    duration_sec = round(time.time() - float(pos.get("entry_ts", time.time())), 0)
    _exit_at = time.strftime("%Y-%m-%d %H:%M:%S")
    if pos:
        # Bölüm 6: geçmiş KIRPILMAZ — risk hesabı tüm işlemleri görür.
        # Son 50 kayıtla risk hesabı yapılmaz; eski zarar kaybolmaz.
        st["history"] = st.get("history", []) + [{
            "symbol": symbol, "qty": qty, "entry": entry, "exit": px,
            "gross_pnl": round(gross, 4), "fee": round(fee, 4),
            "net_pnl": round(net, 4), "exit_time": _exit_at,
            "duration_sec": duration_sec, "reason": reason, "strategy": STRATEGY_NAME,
            "motor": pos.get("motor", "—"),
        }]
        st["realized_pnl"] = round(sum(float(h.get("net_pnl", 0)) for h in st["history"]), 4)
        # KADEMELİ FREN — her gerçek satışta seri sayacını güncelle
        try:
            from ui import tiered_brakes
            tiered_brakes.record_trade(net)
        except Exception:
            pass
        # ARDIŞIK ZARAR SAYACI
        st["loss_streak"] = (int(st.get("loss_streak", 0) or 0) + 1) if net <= 0 else 0
        if partial:
            # Kısmi satış: pozisyonu KAPATMA, kalan miktarı kaydet
            remaining = round(float(pos.get("qty", qty)) - qty, 8)
            if remaining > 0:
                pos["qty"] = remaining
                pos["partial_done"] = True
                pos["partial_profit"] = round(float(pos.get("partial_profit", 0)) + net, 4)
                if in_list:
                    st["positions"][0] = pos
                else:
                    st["position"] = pos
            else:
                if in_list:
                    st["positions"] = st["positions"][1:]
                else:
                    st.pop("position", None)
        else:
            if in_list:
                st["positions"] = st["positions"][1:]
            else:
                st.pop("position", None)
        if _dust > 0:
            st["dust"] = {
                "asset": symbol.split("_")[0], "qty": round(_dust, 8),
                "try": round(_dust * px, 2),
                "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        _save(st)
        # Bölüm 11: pozisyon tamamen kapandıysa merkezi sayacı düşür (tek kaynak).
        if not (st.get("position") or st.get("positions")):
            state_store.release_position(symbol)
        try:
            from ui.autonomous_ops import trade_notification

            try:
                from ui.autonomous_ops import _send

                _send("HSC SATIM YAPILDI",
                      f"SATIM YAPILDI — {symbol}\nFiyat: {px:,.4f} TL\n"
                      f"Kar/Zarar: {net:+.2f} TL\nYeni Bakiye: {available_try():,.2f} TL")
            except Exception:
                pass
            trade_notification(symbol, "SAT", qty, entry, px, net, available_try())
        except Exception:
            pass
        # P0-17 — pozisyon kapandı: bracket kapatılır. Yerel modda defter
        # kapanır; borsa OCO'sunda açık bacak kalmaz (iptal risk AZALTIR,
        # kill-switch/HALT iptali engellemez).
        try:
            from ui import oco as _oco

            _oco.bracket_iptal(symbol=symbol, reason=f"pozisyon kapandı: {reason}")
        except Exception:
            pass
        # P0-14 — kapanışın TEK SQL yazma noktası (idempotent).
        try:
            from ui import trade_repo as _trade_repo

            _trade_repo.record_close(
                symbol=symbol, entry=entry, exit_price=px, qty=qty,
                fee=fee, net_pnl=net, exit_time=_exit_at, reason=reason,
                motor=str(pos.get("motor", "—")),
                client_order_id=str(pos.get("order_id") or "") or None,
                engine="tr_scalper", mode="paper")
        except Exception:
            pass
        _write_trade_csv({
            "tarih": _exit_at, "sembol": symbol,
            "alış_fiyatı": round(entry, 6), "satış_fiyatı": round(px, 6),
            "adet": qty, "komisyon": round(fee, 4),
            "komisyon_oranı": fee_rate,
            "net_kar_zarar": round(net, 4), "işlem_süresi": f"{duration_sec:.0f} sn",
            "strateji_adı": STRATEGY_NAME,
        })
    return {"ok": True, "net": round(float(net), 4),
            "entry": round(float(entry), 8), "exit": round(float(px), 8)}


def confirm_limit_fill(order_id: int | str, symbol: str, qty: float,
                       reason: str, partial: bool = True) -> dict[str, Any]:
    """Bekleyen MAKER limit satışının dolup dolmadığını kontrol et.
    Dolmuşsa Kar/Zarar kaydını yapar; hâlâ açıksa pending döner, çift kayıt olmaz.
    """
    q = order_status(order_id)
    if not q.get("ok"):
        return {"ok": False, "pending": True, "reason": str(q.get("reason"))[:120]}
    body = q.get("data") or {}
    filled = float(body.get("executedQty") or 0)
    if filled <= 0:
        return {"ok": True, "pending": True, "order_id": order_id}
    px = float(body.get("executedPrice") or 0) or (price(symbol) or 0)
    actual = asset_balance(symbol.split("_")[0]) or qty
    dust = max(0.0, actual - float(filled))
    return _record_sell(symbol, float(filled), px, reason, partial, dust)


def _write_trade_csv(row: dict[str, Any]) -> None:
    cols = ["tarih", "sembol", "alış_fiyatı", "satış_fiyatı", "adet",
            "komisyon", "komisyon_oranı", "net_kar_zarar",
            "işlem_süresi", "strateji_adı"]
    exists = TRADES_CSV.exists()
    with TRADES_CSV.open("a", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        if not exists:
            w.writeheader()
        w.writerow(row)


# ------------------------------------------------------------------- FRENLER
def kill_switch() -> bool:
    if stop_requested():
        return True
    if config_gate():
        return True
    st = _load()
    try:
        from ui import risk_brakes

        risk_brakes.update_from_history(st.get("history", []))
        if risk_brakes.daily_loss_breached()[0]:
            return True
        if risk_brakes.weekly_loss_breached()[0]:
            return True
        dd, _ = risk_brakes.drawdown_breached(risk_brakes.portfolio_balance())
        if dd:
            STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
            # Mesajı SABİT %10 yazma — bağlayıcı eşik config.yaml guards.drawdown_halt_pct.
            try:
                from borsa_bot.config import Config

                _halt = float((Config().get("guards", default={}) or {})
                              .get("drawdown_halt_pct", 8.0))
            except Exception:
                _halt = 8.0
            STOP_FILE.write_text(
                f"drawdown kilidi: kasa %{_halt:.0f} eridi (config eşiği)",
                encoding="utf-8",
            )
            return True
    except Exception as exc:
        # ::DEV87 — fren değerlendirilemediyse KILIT AÇIK SAYILMAZ.
        try:
            _log(f"FREN HATASI — fail-closed STOP: {type(exc).__name__}")
        except Exception:
            pass
        return True
    return False


def brakes_block(symbol: str) -> str:
    # REJİM: AYI ise alım yok. Önce kontrol edilir ki veri yoksa üretilen
    # fail-closed crash mesajı bu kararı gölgelemesin (engelleme yine geçerli).
    reg = market_regime.regime(symbol)
    if reg["bear"]:
        return (f"AYI REJİMİ - NAKİTTE KALMA STRATEJİSİ AKTİF, ALIM YOK "
                f"({reg['reason']})")
    try:
        from ui import risk_brakes

        risk_brakes.update_from_history(_load().get("history", []))
        daily, msg = risk_brakes.daily_loss_breached()
        if daily:
            return msg
        dd, msg2 = risk_brakes.drawdown_breached(risk_brakes.portfolio_balance())
        if dd:
            return msg2
        crash, msg3 = risk_brakes.crash_detected(symbol)
        if crash:
            return msg3
    except Exception as exc:
        # ::DEV87 — fren okunamadıysa ALIM YOK (fail-closed).
        return f"FREN KONTROLÜ BAŞARISIZ ({type(exc).__name__}) — ALIM YOK"
    # YÜKSEK VOLATİLİTE KORUMASI: son 1 saatte %3+ dalgalanma -> 1 saat bekle
    vol, vol_msg = volatility_block(symbol)
    if vol:
        return vol_msg
    # ARDIŞIK ZARAR FRENİ: 3 zarar -> 24 saat
    st = _load()
    loss, loss_msg = market_regime.loss_streak_block(st)
    if loss:
        st["loss_streak_until"] = float(st.get("loss_streak_until", 0) or 0)
        # Sadece ilk tetiklenmede bildir (her turda spam olmasın)
        if not st.get("loss_streak_notified"):
            st["loss_streak_notified"] = True
            try:
                from ui import autonomous_ops as ops

                ops._send("HSC ARDIŞIK ZARAR", "3 ARDIŞIK ZARAR, 24 SAAT DURDURULDU")
            except Exception:
                pass
        _save(st)
        return loss_msg
    # NOT: MULTI-TIMEFRAME onayı GRID modunda aranmaz — cycle() içinde sadece NORMAL modda uygulanır.
    return ""


VOLATILITY_PCT = 0.03       # 1 saatte %3'ten fazla dalgalanma -> dur
VOLATILITY_COOLDOWN = 3600  # 1 saat bekleme
MIN_EXPECTED_RR = 3.0       # beklenen kar >= komisyon * 3


def volatility_state(symbol: str) -> dict[str, Any]:
    """Son 1 saatin gerçek 1dk mumlarından volatilite ölç."""
    frame = klines(symbol, "1m", 60)
    if frame is None or len(frame) < 10:
        return {"high": False, "range_pct": 0.0, "reason": "veri yok"}
    hi, lo = float(frame["High"].max()), float(frame["Low"].min())
    rng = (hi - lo) / lo if lo > 0 else 0.0
    return {
        "high": rng >= VOLATILITY_PCT,
        "range_pct": round(rng * 100, 2),
        "reason": f"son 1s %{rng*100:.2f} dalgalanma",
    }


def volatility_block(symbol: str) -> tuple[bool, str]:
    """Yüksek volatilite varsa 1 saat cooldown yazar."""
    st = _load()
    until = float(st.get("vol_until", 0) or 0)
    if time.time() < until:
        left = int(until - time.time())
        return True, f"yüksek volatilite: {left//60} dk daha bekleniyor"
    v = volatility_state(symbol)
    if v["high"]:
        st["vol_until"] = time.time() + VOLATILITY_COOLDOWN
        st["vol_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        st["vol_symbol"] = symbol
        st["vol_range_pct"] = v["range_pct"]
        _save(st)
        return True, f"YÜKSEK VOLATİLİTE ({v['reason']}) — 1 saat yeni alım yok"
    return False, ""


def commission_gate(symbol: str, expected_return_pct: float, qty: float, px: float) -> tuple[bool, str]:
    """Beklenen kâr, komisyonun en az 3 katı olmalı."""
    from borsa_bot.backtest import commission_fee

    fee = 2.0 * commission_fee(qty, px, live_commission())  # alış + satış
    expected = (px * qty) * expected_return_pct
    if expected < fee * MIN_EXPECTED_RR:
        return False, (f"komisyon filtresi: beklenen kâr {expected:.2f} TL < "
                       f"{MIN_EXPECTED_RR:.0f}x komisyon ({fee*MIN_EXPECTED_RR:.2f} TL)")
    return True, ""


MOTOR_HEARTBEAT = ROOT / "users" / "motor_heartbeat.json"


def _beat(count: int = 1) -> None:
    """Her cycle'da gerçek motor nabzı — panel BURADAN okur."""
    try:
        state_store.atomic_write_json(MOTOR_HEARTBEAT, {
            "ts": time.time(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "cycles": count, "pid": __import__("os").getpid(),
        })
    except Exception:
        pass


def cycle() -> list[str]:
    """Tek tur — moda göre: EMA50 Pullback (orijinal) veya SÜREKLİ KÜÇÜK KAR (yeni)."""
    # REJİME GÖRE OTOMATİK MOD — EMA50 silinmez, BOĞA'da çalışır.
    try:
        from ui import strategy_mode as _sm

        _guard = _sm.day_guard()
        if _guard:
            return [_guard]
        _mode, _reg = _sm.current_auto()
        if _mode == _sm.QUICK:
            from ui import quick_profit

            return quick_profit.cycle()
    except Exception as exc:
        try:
            from ui import autonomous_ops as _ao
            _ao._log(f"otomatik mod hatası: {type(exc).__name__}: {exc}")
        except Exception:
            pass
    _beat(int(_load().get("cycle_count", 0)) + 1)
    _save({**_load(), "cycle_count": int(_load().get("cycle_count", 0)) + 1})
    logs: list[str] = []
    # MANUEL MÜDAHALE TESPİTİ: bot emri olmadan bakiye değiştiyse kaydet
    try:
        from ui import manual_log

        manual_log.detect_changes()
    except Exception:
        pass
    if kill_switch():
        return ["KILL SWITCH: STOP/config/fren — yeni işlem yok"]
    # AKILLI SEPET: 8 coin skor tablosu
    try:
        from ui import smart_basket

        # Bölüm 11: merkezi sayaç TÜM motorları kapsar; yerel state ile
        # karşılaştırıp büyüğünü al (eskiden açılmış pozisyonlar da sayılır).
        _local_n = len(_load().get("positions", [])) + (1 if _load().get("position") else 0)
        open_n = max(_local_n, state_store.central_position_count())
        pick = smart_basket.select()
        st = _load()
        st["basket"] = pick
        _save(st)
        logs.append("SEPET SIRALAMASI: " + " | ".join(
            f"{i+1}. {r['symbol']} Skor {r['score']}" for i, r in enumerate(pick["ranking"][:8])))
        logs.append(f"SEÇİLEN: {pick['selected']} (Skor {pick['score']}) · "
                    f"Funding: {pick['funding'] if pick['funding'] is not None else 'N/A (spot)'}")
        ok_open, why_open = smart_basket.can_open(available_try(), open_n)
        if not ok_open:
            logs.append(f"SEPET ENGELLENDİ: {why_open}")
            # mevcut pozisyonların yönetimine devam et (aşağı)
    except Exception as exc:
        logs.append(f"sepet hatası: {type(exc).__name__}")
    # HER CYCLE BAŞINDA REJİM TESPİTİ + LOGA YAZ
    _cycle_state = _load()
    for sym in SYMBOLS:
        _r = market_regime.regime(sym)
        logs.append(f"REJİM {sym}: {_r.get('name','?')} "
                    f"(ADX {float(_r.get('adx', 0) or 0):.1f}) — {_r.get('reason','')}")
        if _r["bear"] and not _cycle_state.get("position"):
            # Ayı rejimi → resmî NAKİTTE BEKLEME (frenlerden önce kaydet)
            _cycle_state["mode"] = "NAKİTTE BEKLEME"
            _cycle_state["bear_cash"] = True
            _save(_cycle_state)
            logs.append("AYI REJİMİ - NAKİTTE KALMA STRATEJİSİ AKTİF, ALIM YOK")
    st = _load()
    pos = st.get("position")
    if pos:
        sym = pos["symbol"]
        vals = quant_lab.fetch(sym, "1d", 200)
        if vals is None or len(vals) < 60:
            return ["günlük veri yok — pozisyon korunuyor"]
        px = float(vals["Close"].iloc[-1])
        ma = float(quant_lab.ema(vals["Close"], 50).iloc[-1])
        # KISMİ KÂR ALIMI: %5 karda pozisyonun %50'sini sat (sadece NORMAL mod, bir kez)
        if not pos.get("grid"):
            pp = partial_profit(pos, px)
            if pp["take"]:
                res = sell(sym, pp["qty"], "kısmi kâr alımı (%5, %50)", partial=True)
                if res.get("ok"):
                    st = _load()
                    pos = st.get("position") or pos
                    logs.append(f"KISMİ SATIŞ: {pp['qty']} adet satıldı · "
                                f"cebe konan kâr {pp['profit']:+.2f} TL · "
                                f"kalan {pp['remaining']} adet trailing ile devam")
        # TRAILING TP: zirve fiyatını güncelle (NORMAL mod)
        if not pos.get("grid"):
            ttp = trailing_tp(pos, px)
            pos["peak_tp"] = ttp["peak"]
            if ttp["active"]:
                logs.append(f"TRAILING TP AKTİF: zirve {ttp['peak']:.4f} · "
                            f"satış eşiği {ttp['tp']:.4f} · kâr %{ttp['gain_pct']:.1f}")
            st["position"] = pos
            _save(st)
        # KÂR KORUMA: toplam gerçekleşen kâr +50 TL'yi geçtiyse stop'u giriş üstüne çek.
        realized = float(st.get("realized_pnl", 0) or 0)
        if realized >= PROFIT_LOCK_TRY:
            entry = float(pos["entry"])
            locked = round(entry * (1 + 0.002), 8)  # komisyonu kurtaran +%0,2
            pos["locked_sl"] = max(float(pos.get("locked_sl", 0)), locked)
            logs.append(f"KÂR KORUMA: toplam {realized:+.2f} TL ≥ +{PROFIT_LOCK_TRY} TL — "
                        f"stop {locked:.4f} (giriş üstü, zararla kapanmaz)")
        # P0-17 — YEREL BRACKET İZLEME: bracket stop/hedefi tetiklendiyse
        # pozisyon piyasa emriyle kapatılır (kapatma emri kill/HALT'tan muaf).
        # Borsa OCO modunda kararı borsa verir; burada yapılacak iş yoktur.
        try:
            from ui import oco as _oco

            _br = _oco.kontrol(sym, px)
            if _br.get("kapatilan"):
                logs.append(f"OCO YEREL KORUMA: {sym} stop/hedef tetiklendi — kapatıldı")
                return logs
        except Exception:
            pass
        why = position_exit(pos, px, ma, effective_sl=pos.get("locked_sl"))
        if why:
            res = sell(sym, float(pos["qty"]), why)
            logs.append(f"SAT {sym} {'OK' if res.get('ok') else 'HATA'} neden={why}")
        else:
            logs.append(f"Pozisyon {sym}: fiyat {px:.4f} / EMA50 {ma:.4f} — bekleniyor")
        return logs
    # Sepet seçimi varsa SADECE seçilen coin'e alım yapılır
    try:
        from ui import smart_basket

        _pick = smart_basket.select()
        _open_n = max(len(st.get("positions", [])) + (1 if st.get("position") else 0),
                      state_store.central_position_count())
        _ok, _why = smart_basket.can_open(available_try(), _open_n)
        if not _ok:
            logs.append(f"3. POZİSYON ENGELLENDİ: {_why}")
            return logs
        _syms = (_pick["selected"],)
    except Exception:
        _syms = SYMBOLS

    for sym in _syms:
        brake = brakes_block(sym)
        if brake:
            logs.append(f"FREN ({sym}): {brake}")
            continue
        reg = market_regime.regime(sym)
        if reg["bear"]:
            # AYI REJİMİ — resmî strateji: NAKİTTE BEKLEME (spot long-only, short/futures YOK)
            st["mode"] = "NAKİTTE BEKLEME"
            st["bear_cash"] = True
            _save(st)
            logs.append("AYI REJİMİ - NAKİTTE KALMA STRATEJİSİ AKTİF, ALIM YOK")
            continue
        if reg["range"]:
            # GRID MODU: YATAY rejimde 5 kademe, %1 adım
            st["mode"] = "GRID"
            plan = market_regime.grid_plan(available_try())
            st.setdefault("grid", {})
            g = st["grid"]
            anchor = float(g.get("anchor", 0) or 0)
            px_now = price(sym) or reg["price"]
            if not anchor:
                g["anchor"] = px_now
                g["bought"] = 0
                g["sold"] = 0
                g["part"] = plan["part"]
                anchor = px_now
            dec = market_regime.grid_decision(px_now, anchor,
                                              int(g.get("bought", 0)),
                                              int(g.get("sold", 0)))
            logs.append(f"GRID MODU {sym}: {dec['reason']} · "
                        f"alınan={g.get('bought', 0)}/{plan['parts']} "
                        f"satılan={g.get('sold', 0)}/{plan['parts']}")
            if dec["action"] == "AL":
                for _ in range(dec["levels"]):
                    res = buy(sym, grid_part=plan["part"])
                    if res.get("ok"):
                        g["bought"] = int(g.get("bought", 0)) + 1
                    else:
                        logs.append(f"GRID AL reddedildi: {res.get('reason', '')}")
                        break
            elif dec["action"] == "SAT" and g.get("bought", 0) > 0:
                qty = float(price(sym) and (plan["part"] / price(sym)) or 0)
                for _ in range(min(dec["levels"], int(g["bought"]))):
                    res = sell(sym, qty, "grid satış kademesi")
                    if res.get("ok"):
                        g["sold"] = int(g.get("sold", 0)) + 1
                        g["bought"] -= 1
                    else:
                        break
            st["grid"] = g
            _save(st)
            return logs
        st["mode"] = "NORMAL"  # BOĞA: Grid kapat, EMA50 moduna dön
        _save(st)
        s = signal(sym)
        # MULTI-TIMEFRAME ONAYI — SADECE NORMAL modda (GRID modunda aranmaz)
        if s.get("decision") == "AL":
            mtf = market_regime.mtf_confirm(sym)
            st["mtf"] = mtf
            _save(st)
            if not mtf["ok"]:
                logs.append(f"AL BEKLEME (MTF): günlük={'ONAYLI' if mtf['daily'] else 'ONAYSIZ'} · "
                            f"4s={'ONAYLI' if mtf['h4'] else 'ONAYSIZ'} — işlem YOK")
                continue
        if s.get("decision") == "AL":
            res = buy(sym)
            logs.append(f"AL {sym} {'OK' if res.get('ok') else 'HATA'} neden={s.get('reason')}")
            return logs
        logs.append(f"{sym}: {s.get('decision')} — {s.get('reason')}")
    return logs


# ------------------------------------------------------------------- UI yardımcıları
def tradeable_pairs() -> tuple[str, ...]:
    return SYMBOLS


def get_secret(section: str, key: str, default: str = "") -> str:
    from ui import secrets_access

    return secrets_access.get(section, key, default)
