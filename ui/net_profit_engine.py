"""NET KÂR MOTORU — almadan önce net kârı hesaplar, yoksa ALMAZ.

Önceki HSC-AMM hatası: 'spread var' diye alıp, satışta alıştan düşük
fiyatla doluyordu (adverse selection) → 17/18 işlem zararlı.

Bu motorun TEK kuralı:
  alış_fiyat + komisyon + beklenen_kayma + HEDEF_NET_KÂR <= satış_fiyatı
  değilse emir atılmaz.

Dahası: ALIMLAR SADECE YÜKSELİŞ BAŞLADIKTAN SONRA (reversal onayı) yapılır.
Düşen bıçak yakalanmaz. Duruş: 15dk, hedef %1.5, stop %0.8, max 30dk.
"""

from __future__ import annotations

import json
import time
from typing import Any

from borsa_bot.config import Config
from ui import auth
from ui import tr_scalper as t

STATE = auth.USERS_DIR / "net_profit_engine.json"
SYMBOLS = ("BTC_TRY", "ETH_TRY")
CAPITAL = 500.0           # kullanıcı onayı: çok küçük sermaye
PER_TRADE = 50.0          # işlem başına ₺50
COMMISSION_PCT = 0.15     # maker+BNB gidiş-dönüş
EXPECTED_SLIP_PCT = 0.05  # gerçekçi kayma payı
MIN_NET_TRY = 0.30        # işlem başına en az 30 kuruş net kâr
TARGET_GAIN_PCT = 1.5     # satış hedefi
STOP_LOSS_PCT = 0.8       # stop
MAX_HOLD_SEC = 1800       # 30 dk


def _log(msg: str) -> None:
    try:
        from ui import autonomous_ops
        autonomous_ops._log("NET_KAR: " + msg)
    except Exception:
        pass


def _load() -> dict[str, Any]:
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(d: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _costs_pct() -> dict[str, float]:
    """Maliyetler config.yaml `risk` bloğundan (yüzde cinsinden)."""
    try:
        r = dict(Config().get("risk", default={}) or {})
    except Exception:
        r = {}
    commission = abs(float(r.get("commission_pct", COMMISSION_PCT / 100))) * 100
    slippage = abs(float(r.get("slippage_pct", EXPECTED_SLIP_PCT / 100))) * 100
    spread = abs(float(r.get("spread_pct", 0.10))) * 100
    return {"commission": commission, "slippage": slippage, "spread": spread,
            "total": 2 * commission + slippage + spread}  # gidiş+dönüş komisyonu


def observed_exit_quote(symbol: str) -> tuple[float | None, str]:
    """Sadece OKUNAN piyasa verisi — emir yok, ağa trade çağrısı yok.

    Önce Binance TR gerçek emir defterindeki en iyi ALIŞ (bid) fiyatını,
    o yoksa son işlem fiyatını döndürür. Kotasyon gelmezse (None, sebep)
    → kapı fail-closed.

    ::DEV — Ölçüldü: eski kod `/open/v1/depth` (404) çağırıyor ve sembolü
    alt çizgisiz gönderiyordu (`BTCTRY` → hata 2802). Sonuç: HEI/NIGHT/ACT
    için hiç satış kotasyonu yoktu. Doğru yol `/open/v1/market/depth` +
    `BASE_TRY` biçimi.
    """
    try:
        from ui import binance_tr_bot as _bt

        ok, data = t._request("/open/v1/market/depth",
                              {"symbol": _bt._symbol(symbol), "limit": 5})
        if ok and isinstance(data, dict):
            payload = data.get("data") if isinstance(data.get("data"), dict) else data
            bids = payload.get("bids") or []
            if bids:
                bid = float(bids[0][0])
                if bid > 0:
                    return bid, "orderbook_bid"
    except Exception:
        pass
    try:
        px = t.price(symbol)
        if px and float(px) > 0:
            return float(px), "last_price"
    except Exception:
        pass
    return None, "bağımsız satış kotasyonu yok"


def gate(
    buy_px: float,
    target_px: float | None = None,
    *,
    symbol: str | None = None,
    observed_sell_px: float | None = None,
) -> tuple[bool, str]:
    """Net kâr kapısı — almadan ÖNCE çağrılır.

    KRİTİK: `target_px` artık KANIT DEĞİL. Eski kod hedefi `px*1.015` olarak
    kendi üretip "brüt %1.5" sayıyor, kapı hep geçiyordu. Artık satış fiyatı
    `observed_sell_px` ya da canlı kotasyon (`symbol`) üzerinden BAĞIMSIZ
    gözlemlenir; veri yoksa NO-GO (fail-closed).
    """
    target_note = ""
    if target_px is not None:
        target_note = f" [hedef {target_px:.2f} = taslak, KANIT DEĞİL]"
    if observed_sell_px is None:
        if not symbol:
            return False, (f"NET KÂR KAPISI: bağımsız satış kotasyonu belirtilmedi{target_note} "
                           "→ NO-GO (kendi ürettiğimiz hedef kanıt olamaz)")
        observed_sell_px, source = observed_exit_quote(symbol)
        if observed_sell_px is None:
            return False, (f"NET KÂR KAPISI: {symbol} için {source}{target_note} → NO-GO")
    else:
        source = "caller_observed"
    buy_px = float(buy_px)
    observed_sell_px = float(observed_sell_px)
    if not (buy_px > 0 and observed_sell_px > 0):
        return False, f"NET KÂR KAPISI: geçersiz fiyatlar ({buy_px}, {observed_sell_px}) → NO-GO"

    c = _costs_pct()
    gross = (observed_sell_px - buy_px) / buy_px * 100
    net_pct = gross - c["total"]
    net_try = PER_TRADE * net_pct / 100
    ok = net_try >= MIN_NET_TRY
    msg = (f"NET KÂR KAPISI: alış {buy_px:.2f} → GÖZLEMLENEN satış {observed_sell_px:.2f} "
           f"({source}, brüt %{gross:.2f} - komisyon %{c['commission']:.2f}x2 - spread "
           f"%{c['spread']:.2f} - kayma %{c['slippage']:.2f} = net %{net_pct:.2f}) "
           f"≈ {net_try:+.2f} TL{target_note} → {'EMİR AT' if ok else 'ALIM YOK'}")
    return ok, msg


def reversal_ok(symbol: str) -> tuple[bool, str]:
    """Düşüş sonrası yukarı dönüş var mı? (15dk, SMA20 üstü + son 2 mum yeşil)"""
    try:
        k = t.klines(symbol, "15m", 30)
        c = [float(x) for x in k["Close"].tolist()]
        if len(c) < 22:
            return False, "veri yetersiz"
        sma20 = sum(c[-20:]) / 20
        son_yukari = c[-1] > c[-2] and c[-2] > c[-3]
        fiyat_ustunde = c[-1] > sma20
        ok = son_yukari and fiyat_ustunde
        return ok, (f"15dk reversal: son2 mum {'YEŞİL' if son_yukari else 'KIRMIZI'}, "
                    f"fiyat {c[-1]:.2f} {'>' if fiyat_ustunde else '<'} SMA20 {sma20:.2f}")
    except Exception as exc:
        return False, f"reversal veri hatası: {exc}"


def step() -> list[str]:
    logs: list[str] = []
    st = _load()
    inv = st.get("position")
    if inv:
        px = t.price(inv["symbol"]) or 0
        if px >= inv["target"]:
            res = t.sell(inv["symbol"], inv["qty"], "NET_KAR TP")
            net = res.get("net") if isinstance(res, dict) else None
            logs.append(f"SATIŞ (hedef): {inv['symbol']} {inv['qty']} @ {px:.2f} net={net}")
            st["position"] = None
            _save(st)
            return logs
        if px <= inv["stop"] or time.time() - float(inv["at"]) > MAX_HOLD_SEC:
            res = t.sell(inv["symbol"], inv["qty"], "NET_KAR stop/zaman")
            logs.append(f"SATIŞ (stop/zaman): {inv['symbol']} @ {px:.2f}")
            st["position"] = None
            _save(st)
            return logs
        return logs

    # Ölü `day_pnl` kontrolü kaldırıldı: hiçbir yere yazılmıyordu. Günlük zarar
    # freni artık tek kaynaktan (config.yaml guards) okunan risk_brakes üzerinden.
    try:
        from ui import risk_brakes

        breached, rmsg = risk_brakes.daily_loss_breached()
        if breached:
            return [f"GÜNLÜK ZARAR FRENİ: {rmsg} — yeni alım yok"]
        haftalik, hmsg = risk_brakes.weekly_loss_breached()
        if haftalik:
            return [f"HAFTALIK ZARAR FRENİ: {hmsg} — yeni alım yok"]
    except Exception:
        return ["ZARAR FRENİ: durum okunamadı → NO-GO (fail-closed)"]

    for sym in SYMBOLS:
        ok_rev, why = reversal_ok(sym)
        if not ok_rev:
            logs.append(f"{sym}: {why} → alım yok")
            continue
        px = t.price(sym) or 0
        target = px * (1 + TARGET_GAIN_PCT / 100)  # SAT hedefi taslağı (kanıt değil)
        ok_gate, gmsg = gate(px, target, symbol=sym)
        logs.append(gmsg)
        if not ok_gate:
            continue
        bal = t.asset_balance("TRY") or 0
        if bal < PER_TRADE:
            return logs + ["bakiye yetersiz"]
        qty = round(PER_TRADE / px, 8)
        res = t._order(sym, 0, qty, price_limit=px, post_only=True)
        if isinstance(res, dict) and res.get("ok"):
            st["position"] = {"symbol": sym, "qty": qty, "entry": px,
                              "execution": "maker", "entry_order_type": "limit",
                              "target": target, "stop": px * (1 - STOP_LOSS_PCT / 100),
                              "at": time.time()}
            _save(st)
            logs.append(f"ALIM: {sym} {qty} @ {px:.2f} · hedef {target:.2f} · stop {st['position']['stop']:.2f}")
        break
    return ["NET_KAR: " + x for x in logs]
