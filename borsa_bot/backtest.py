"""
Geriye dönük test (backtest) modülü — TEK yürütme (execution) kaynağı.

Bu modül, proje içindeki tüm backtest motorlarının kullandığı *tek* dolum
modelidir. ``ui/quant_lab.py::backtest`` sinyalleri buraya devreder; böylece
aynı OHLC + sinyal her zaman aynı giriş/çıkış listesini üretir.

Olay tabanlı günlük simülasyon:
- Sinyal günün kapanışında üretilir; işlem ``execution=next_close`` (varsayılan)
  ile ertesi günün kapanışında yapılır. ``same_close`` yalnızca uyumluluk içindir.
- Stop-loss / take-profit günlük High/Low ile kontrol edilir (giriş günü hariç).
  Koruma durdu *tetiklendiği bar*da dolar; çıkış tarihi de o bardır (i+1 DEĞİL).
- Gap-fill gerçekçiliği: long pozisyonda bar open stop'u geçmişse (aşağı
  boşluk) dolum ``min(stop, open)`` fiyatındandır; hedef için ``max(target, open)``.
- AL sinyalinde alınır, SAT sinyalinde çıkılır; ``max_hold`` verilirse zaman
  çıkışı da uygulanır.
- Komisyon, kayma (slippage) VE spread maliyetleri dürüstçe düşülür. Net metrikler
  (``net_pnl`` / ``net_pnl_pct`` / ``net_win_rate_pct`` / ``total_net_pnl``) hem
  işlem kayıtlarında hem de özet metriklerde yer alır.
- Puan, canlı sinyal motoruyla aynı şekilde normalize edilir.

Bölüm 9 (backtest doğruluğu) sözleşmesi:
- Sonuç, maliyet sonrası (NET) getiri/kâr faktörü/kazanma/beklenti, al-sat
  getirisi, max düşüş, günlük kayıp, komisyon, kayma varsayımı, en kötü 5
  işlem ve en uzun kayıp serisini GERÇEK tarihlerle yayınlar.
- Tek pencere koşuları ``walk_forward_verified=False`` uyarısı taşır;
  ``run_walk_forward`` yalnızca gerçekten >=2 fold çalıştıysa bunu True yapar.
- NET kazanan tanımı ``net_pnl_pct > 0``'dur; brüt kazanan NET kazanan değildir.
- ``live_approved`` ASLA otomatik True olmaz (net beklenti <= 0 ise gerekçe
  ile birlikte False döner).
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

# Desteklenen execution modları. Bilinmeyen değer güvenli varsayılana düşer.
EXECUTION_NEXT_CLOSE = "next_close"
EXECUTION_SAME_CLOSE = "same_close"

_BUY_SIGNALS = ("STRONG_BUY", "BUY")
_SELL_SIGNALS = ("SELL", "STRONG_SELL")


def _normalize_signal(value: Any) -> str:
    """Dışarıdan gelen sinyali motorun sinyal diline çevir (bool/str)."""
    if isinstance(value, bool):
        return "BUY" if value else "NEUTRAL"
    if value is None:
        return "NEUTRAL"
    token = str(value).strip().upper()
    if token in _BUY_SIGNALS or token in ("AL", "TRUE", "1"):
        return "BUY"
    if token in _SELL_SIGNALS or token in ("SAT",):
        return "SELL"
    return "NEUTRAL"


def execution_price(raw_price: float, side: str, *, slippage: float = 0.0,
                    spread: float = 0.0) -> float:
    """TEK dolum fiyatı kuralı: alışta maliyet eklenir, satışta düşülür."""
    raw = float(raw_price)
    cost = float(slippage) + float(spread) / 2.0
    return raw * (1.0 + cost) if str(side).upper() == "BUY" else raw * (1.0 - cost)


def commission_fee(qty: float, price: float, commission_pct: float) -> float:
    """TEK komisyon kuralı: miktar * fiyat * tek yön oran."""
    return float(qty) * float(price) * float(commission_pct)


def entry_notional(qty: float, price: float, commission_pct: float) -> float:
    """Alışta kasadan çıkan toplam (komisyon dahil)."""
    return float(qty) * float(price) * (1.0 + float(commission_pct))


def exit_proceeds(qty: float, price: float, commission_pct: float) -> float:
    """Satışta kasaya giren net tutar (komisyon düşülmüş)."""
    return float(qty) * float(price) * (1.0 - float(commission_pct))


def position_qty(capital: float, fill_price: float, position_size_pct: float,
                 multiplier: float = 1.0) -> float:
    """TEK pozisyon büyüklüğü kuralı (2 hane kırpma)."""
    if fill_price <= 0:
        return 0.0
    ham = float(capital) * float(position_size_pct) * float(multiplier) / float(fill_price)
    return math.floor(ham * 100.0) / 100.0


def _fingerprint(cfg: dict[str, Any]) -> str:
    """Parametrelerin parmak izi — OOS'te yeniden ayar yapılmadığını kanıtlar.

    Aynı cfg walk-forward boyunca değişmeden kullanılırsa tüm fold'ların
    parmak izi birebir aynı olur. PARAMETRE optimizasyonu burada yapılmaz;
    yalnızca kayıt altına alınır.
    """
    import json

    return json.dumps(cfg, sort_keys=True, default=str, ensure_ascii=False)


def run_backtest(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    signals_override: list[str] | None = None,
    stop_prices: list[float] | None = None,
    target_prices: list[float] | None = None,
    max_hold: int | None = None,
    signal_source_fn: Any | None = None,
    walk_forward_verified: bool = False,
    walk_forward_folds: int = 0,
    oos_params_locked: bool = False,
    walk_forward_meta: dict[str, Any] | None = None,
    paper: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Tek yürütme motoru.

    ``signals_override`` verilirse gösterge/sinyal motoru atlanır ve verilen
    sinyal dizisi (bar başına ``BUY``/``SELL``/``NEUTRAL``) kullanılır. Bu, dış
    stratejilerin (örn. quant_lab) aynı dolum kurallarını kullanmasını sağlar.
    ``stop_prices`` / ``target_prices`` bar indeksli mutlak fiyat listeleridir;
    verilmediğinde config yüzdeleri kullanılır. ``max_hold`` pozisyon açıldıktan
    sonra geçmesi gereken bar sayısıdır (zaman çıkışı).

    ``signal_source_fn`` verilirse sinyaller ``fn(prefix, i)`` çağrısıyla, yalnızca
    ``i``'ye kadar olan (gelecek içermeyen) veri üzerinden üretilir. Bu, dış
    stratejiler için look-ahead doğrulaması sağlar: override ile kaynak arasında
    uyuşmayan barlar ``look_ahead_violations`` olarak sayılır ve kaynak (nedensel)
    sinyal kullanılır. ``walk_forward_*`` / ``oos_params_locked`` yalnızca gerçek
    walk-forward orkestrasyonu (``run_walk_forward``) tarafından doldurulur;
    tek pencere çağrılarında varsayılan False'dur (asla taklit edilmez).
    """
    bt_cfg = cfg.get("backtest", {}) or {}
    risk_cfg = cfg.get("risk", {}) or {}
    thresholds = cfg.get("signal_thresholds", {}) or {}

    initial_capital = float(risk_cfg.get("initial_capital", 100000))
    commission = float(risk_cfg.get("commission_pct", 0.0015) or 0)
    slippage = float(risk_cfg.get("slippage_pct", 0.0) or 0)
    stop_loss_pct = float(risk_cfg.get("stop_loss_pct", 0.05) or 0)
    take_profit_pct = float(risk_cfg.get("take_profit_pct", 0.10) or 0)

    # config.yaml:64-65 — spread_pct + journal_costs. Maliyet defteri kapalı
    # değilse spread'in yarısı alışta, yarısı satışta fiyata eklenir. Eksik
    # anahtarlarda güvenli varsayılan: spread 0, maliyet defteri açık.
    spread_pct = float(risk_cfg.get("spread_pct", 0.0) or 0)
    if not bool(risk_cfg.get("journal_costs", True)):
        spread_pct = 0.0
    half_spread = spread_pct / 2.0

    # max_positions: bu motor tek pozisyonlu olduğundan etkili sınır
    # min(1, max_positions)'dur. 0 veya negatif ise YENİ İŞLEM AÇILMAZ.
    max_positions = int(risk_cfg.get("max_positions", 1) or 0)

    from borsa_bot.guards import RiskGuards
    from borsa_bot.indicators import add_cross_flags
    from borsa_bot.signals import _score, score_to_signal

    guards = RiskGuards(cfg.get("guards")) if cfg.get("guards") else None

    original_index = df.index
    # reset_index(drop=True) sonrası DataFrame'in "isim"i 0,1,2... olur. Gerçek
    # tarihleri ayrı tutup dropna ile aynı satırları düşürerek hizalıyoruz;
    # böylece equity curve ve tüm ENTRY/EXIT kayıtları gerçek tarih taşır.
    close_mask = df["Close"].notna()
    date_index = [value for value, keep in zip(original_index, close_mask) if keep]
    df = df.copy().dropna(subset=["Close"]).reset_index(drop=True)
    n = len(df)

    # execution modu dolum barını ve tarihini belirler.
    execution = str(bt_cfg.get("execution", EXECUTION_NEXT_CLOSE)).strip().lower()
    if execution not in (EXECUTION_NEXT_CLOSE, EXECUTION_SAME_CLOSE):
        execution = EXECUTION_NEXT_CLOSE
    same_close = execution == EXECUTION_SAME_CLOSE
    if n < 3:
        return {"error": "Yetersiz veri (en az 3 gün gerekli)."}

    look_ahead_checked = True
    look_ahead_violations = 0
    if signal_source_fn is not None:
        # Look-ahead doğrulaması: sinyal, yalnızca i'ye kadar olan veriyle üretilir.
        # Geleceği okuyan bir override varsa uyuşmazlık sayılır ve nedensel
        # (causal) sinyal kullanılır — sahte işlem açılmaz.
        causal: list[str] = []
        for k in range(n):
            try:
                raw_signal = signal_source_fn(df.iloc[: k + 1], k)
            except Exception:
                raw_signal = None  # hatalı/erişilemeyen kaynak -> nötr
            causal.append(_normalize_signal(raw_signal))
        if signals_override is not None:
            supplied = [_normalize_signal(s) for s in signals_override]
            look_ahead_violations = sum(
                1 for k in range(n)
                if (supplied[k] if k < len(supplied) else "NEUTRAL") != causal[k]
            )
        signals = causal
        scores = [1.0 if sig in _BUY_SIGNALS else 0.0 for sig in signals]
    elif signals_override is not None:
        # Dış strateji sinyalleri: gösterge motorunu_atla_, aynı yürütmeyi kullan.
        override = [str(s) for s in signals_override]
        signals = [(override[i] if i < len(override) else "NEUTRAL") for i in range(n)]
        scores = [1.0 if sig in _BUY_SIGNALS else 0.0 for sig in signals]
        # Kaynak fonksiyonu olmadan override'ın nedenselliği DOĞRULANAMAZ.
        look_ahead_checked = False
    else:
        weights = cfg.get("signal_weights", {})
        # Göstergeler tamamen geçmişe baklı oldukları için tek seferde hesaplanabilir.
        # Her adımda artan pencere oluşturmak O(n^2) yavaşlık yaratıyordu; O(n)'e indirildi.
        flagged = add_cross_flags(df)
        signals = []
        scores = []
        for i in range(n):
            row = flagged.iloc[i]
            prev_row = flagged.iloc[i - 1] if i > 0 else row
            raw, _ = _score(row, prev_row, weights, thresholds, has_prev=i > 0)
            sig, normalized = score_to_signal(raw, weights, thresholds)
            signals.append(sig)
            scores.append(normalized)

    capital = initial_capital
    position = 0.0
    entry_price = 0.0
    stop_price = float("-inf")
    target_price = float("inf")
    entry_index = -1  # giriş gününde stop kontrolü yapılmaz (look-ahead önlemi)
    hold_exit_bar: int | None = None

    trades: list[dict[str, Any]] = []
    equity_curve: list[float] = []
    dates: list[Any] = []
    total_commission_fee = 0.0  # Bölüm 9: ödenen toplam komisyon (giriş + çıkış)
    paper_sayac = 0

    def _paper_fill(side: str, raw_price: float, qty: float, reason: str,
                    date_value: str, bar_index: int, *,
                    stop: float | None = None, target: float | None = None) -> None:
        """Parite kancası: aynı olayı paper_engine'e gerçek dolum olarak yaz."""
        nonlocal paper_sayac
        if not paper:
            return
        try:
            from app.services import paper_engine as pe
        except Exception:
            from backend.app.services import paper_engine as pe
        paper_sayac += 1
        username = str(paper.get("username") or "parite")
        symbol = str(paper.get("symbol") or cfg.get("symbol") or "PARITE")
        res = pe.calistir(
            username, symbol=symbol, side=side, qty=qty, price=raw_price,
            niyet=f"parite:{bar_index}:{side}:{paper_sayac}",
            bar_time=date_value, strategy="backtest_parite",
            stop=(stop if stop is not None and math.isfinite(stop) else None),
            target=(target if target is not None and math.isfinite(target) else None),
            reason=reason, commission_pct=commission, slippage_pct=slippage,
            spread_pct=spread_pct, guard_atla=True,
            initial_capital=paper.get("initial_capital"),
            simdi=paper.get("simdi"),
        )
        if not res.get("ok"):
            raise RuntimeError(f"paper parite dolumu reddedildi: {res.get('reason_code')} {res.get('mesaj')}")

    def _date(position_index: int) -> str:
        """Hizalı date_index'ten gerçek tarihi döndür (yoksa güvenli yedek)."""
        if 0 <= position_index < len(date_index):
            value = date_index[position_index]
            if value is not None:
                return str(value)
        return str(position_index)

    def _close_position(exit_price: float, reason: str, date_value: str, bar_index: int) -> None:
        nonlocal capital, position, entry_price, entry_index, hold_exit_bar, stop_price, target_price
        nonlocal total_commission_fee
        kapanan = position
        pnl_pct = (exit_price - entry_price) / entry_price if entry_price else 0.0
        # Komisyon: girişte (1+c), çıkışta (1-c). Slippage ve spread zaten
        # dolum fiyatlarına yansıdığı için burada sadece komisyon düşülür.
        entry_total = entry_notional(kapanan, entry_price, commission) if entry_price else 0.0
        net_pnl = exit_proceeds(kapanan, exit_price, commission) - entry_total
        net_pnl_pct = net_pnl / entry_total if entry_total else 0.0
        capital += exit_proceeds(kapanan, exit_price, commission)
        cikis_komisyon = commission_fee(kapanan, exit_price, commission)
        total_commission_fee += cikis_komisyon
        if guards is not None:
            day = str(date_index[bar_index])[:10] if bar_index < len(date_index) else date_value[:10]
            guards.register_exit(bar_index, day, pnl_pct * 100, reason)
        trades.append(
            {
                "type": "EXIT",
                "side": "SELL",
                "symbol": str(cfg.get("symbol") or ""),
                "reason": reason,
                "date": date_value,
                "bar_index": bar_index,
                "price": round(exit_price, 4),
                "price_exact": exit_price,
                "qty": round(kapanan, 4),
                "commission": cikis_komisyon,
                "pnl_pct": round(pnl_pct * 100, 2),
                "net_pnl_pct": round(net_pnl_pct * 100, 2),
                "net_pnl": round(net_pnl, 2),
                "capital": round(capital, 2),
            }
        )
        position = 0.0
        entry_price = 0.0
        entry_index = -1
        stop_price = float("-inf")
        target_price = float("inf")
        hold_exit_bar = None

    for i in range(n - 1):
        today = df.iloc[i]
        # execution modu dolum barını ve tarihini belirler.
        exec_index = i if same_close else i + 1
        exec_bar = today if same_close else df.iloc[i + 1]
        exec_price = float(exec_bar["Close"])
        exec_date = _date(exec_index)   # sinyal bazlı işlemlerin dolum tarihi
        stop_bar_date = _date(i)        # koruma durunun tetiklendiği barın tarihi
        sig = signals[i]

        # Koruma katmanı: zirve sermayeyi güncelle ve işlem izni sorgula
        equity_now = capital + (position * float(today["Close"]) if position > 0 else 0.0)
        guard_result = None
        if guards is not None:
            day_now = str(date_index[i])[:10] if i < len(date_index) else stop_bar_date[:10]
            guard_result = guards.evaluate(i, day_now, equity_now)

        # Açık pozisyon: stop / hedef kontrolü (giriş günü hariç)
        if position > 0 and i > entry_index:
            low_today = float(today["Low"])
            high_today = float(today["High"])
            open_today = float(today["Open"])
            exit_price = None
            reason = ""
            if math.isfinite(stop_price) and low_today <= stop_price:
                # Gap-fill: open stop seviyesinin altında ise dolum open'dandır.
                raw = min(stop_price, open_today)
                exit_price = execution_price(raw, "SELL", slippage=slippage, spread=spread_pct)
                reason = "Stop-Loss"
            elif math.isfinite(target_price) and high_today >= target_price:
                # Simetri: open hedefin üstündeyse dolum open'dandır.
                raw = max(target_price, open_today)
                exit_price = execution_price(raw, "SELL", slippage=slippage, spread=spread_pct)
                reason = "Take-Profit"

            if exit_price is not None:
                _paper_fill("SELL", raw, position, reason, stop_bar_date, i)
                # Koruma çıkışı tetiklendiği barın TARIHİNİ taşır (i+1 değil).
                _close_position(exit_price, reason, stop_bar_date, i)
                equity_curve.append(capital)
                dates.append(stop_bar_date)
                continue

        # Zaman çıkışı (max_hold) — korumadan sonra, sinyalden önce.
        if position > 0 and hold_exit_bar is not None and i >= hold_exit_bar:
            _paper_fill("SELL", exec_price, position, "MaxHold", exec_date, exec_index)
            _close_position(execution_price(exec_price, "SELL", slippage=slippage,
                                            spread=spread_pct),
                            "MaxHold", exec_date, exec_index)
            equity_curve.append(capital)
            dates.append(exec_date)
            continue

        # Açık pozisyonda SAT sinyali: ertesi gün kapanışında çık
        if position > 0 and sig in _SELL_SIGNALS:
            _paper_fill("SELL", exec_price, position, "Sinyal", exec_date, exec_index)
            _close_position(execution_price(exec_price, "SELL", slippage=slippage,
                                            spread=spread_pct),
                            "Sinyal", exec_date, exec_index)
            equity_curve.append(capital)
            dates.append(exec_date)
            continue

        # Yeni alım — max_positions <= 0 ise hiç pozisyon açılmaz.
        if (
            position == 0 and max_positions >= 1 and sig in _BUY_SIGNALS and scores[i] > 0
            and (guard_result is None or guard_result["allowed"])
        ):
            fill_price = execution_price(exec_price, "BUY", slippage=slippage, spread=spread_pct)
            size_multiplier = 1.0 if guard_result is None else guard_result["size_multiplier"]
            qty = position_qty(capital, fill_price,
                               float(risk_cfg.get("position_size_pct", 0.10)),
                               size_multiplier)
            if qty > 0:
                cost = entry_notional(qty, fill_price, commission)
                if cost <= capital:
                    capital -= cost
                    total_commission_fee += commission_fee(qty, fill_price, commission)
                    position = qty
                    entry_price = fill_price
                    entry_index = exec_index

                    # Mutlak fiyat listeleri (ATR stop gibi) varsa onlar kullanılır;
                    # aksi halde config yüzdeleri. 0/negatif = koruma kapalı.
                    if stop_prices is not None and exec_index < len(stop_prices) and stop_prices[exec_index] > 0:
                        stop_price = float(stop_prices[exec_index])
                    elif stop_loss_pct > 0:
                        stop_price = entry_price * (1 - stop_loss_pct)
                    else:
                        stop_price = float("-inf")

                    if target_prices is not None and exec_index < len(target_prices) and target_prices[exec_index] > 0:
                        target_price = float(target_prices[exec_index])
                    elif take_profit_pct > 0:
                        target_price = entry_price * (1 + take_profit_pct)
                    else:
                        target_price = float("inf")

                    hold_exit_bar = (exec_index + int(max_hold)
                                     if max_hold is not None and int(max_hold) > 0 else None)
                    _paper_fill("BUY", exec_price, qty, "Giris", exec_date,
                                exec_index, stop=stop_price, target=target_price)
                    trades.append(
                        {
                            "type": "ENTRY",
                            "side": "BUY",
                            "symbol": str(cfg.get("symbol") or ""),
                            "date": exec_date,
                            "bar_index": exec_index,
                            "signal_index": i,
                            "price": round(fill_price, 4),
                            "price_exact": fill_price,
                            "qty": round(qty, 4),
                            "commission": commission_fee(qty, fill_price, commission),
                            "stop": round(stop_price, 4) if math.isfinite(stop_price) else None,
                            "target": round(target_price, 4) if math.isfinite(target_price) else None,
                            "capital": round(capital, 2),
                        }
                    )

        # Gün sonu sermaye, işlemin yapıldığı (ertesi) günün kapanışında işaretlenir
        equity = capital + position * exec_price if position > 0 else capital
        equity_curve.append(equity)
        dates.append(exec_date)

    # Açık kalan pozisyonu son kapanışta kapat (çift sayımı önle)
    if position > 0:
        last_close = float(df.iloc[-1]["Close"])
        last_date = _date(n - 1)
        _paper_fill("SELL", last_close, position, "Son Gün", last_date, n - 1)
        _close_position(execution_price(last_close, "SELL", slippage=slippage,
                                        spread=spread_pct),
                        "Son Gün", last_date, n - 1)
        # Zorunlu kapanışın da equity eğrisinde bir noktası olmalı; aksi halde
        # son pozisyonun kapanışı grafikte/metriklerde kaybolur.
        equity_curve.append(capital)
        dates.append(last_date)

    # Yıllıklandırma: gerçek tarih aralığı varsa onu kullan, yoksa 252 günlük varsayım
    if isinstance(original_index, pd.DatetimeIndex) and len(original_index) >= 2:
        days = (original_index[-1] - original_index[0]).days
        years = max(days / 365.25, 1 / 365.25)
    else:
        years = max(n / 252, 1 / 252)

    meta: dict[str, Any] = {
        "initial_capital": initial_capital,
        "final_equity": capital,
        "commission_pct": commission,
        "slippage_pct": slippage,
        "spread_pct": spread_pct,
        "execution": execution,
        "years": years,
        "first_close": float(df["Close"].iloc[0]),
        "last_close": float(df["Close"].iloc[-1]),
        "first_date": str(date_index[0]) if date_index else "",
        "last_date": str(date_index[-1]) if date_index else "",
        "total_commission": total_commission_fee,
        "total_commission_exact": total_commission_fee,
        "final_equity_exact": capital,
        "guard_snapshot": guards.snapshot() if guards is not None else None,
        "walk_forward_verified": walk_forward_verified,
        "walk_forward_folds": walk_forward_folds,
        "oos_params_locked": oos_params_locked,
        "params_fingerprint": _fingerprint(cfg),
        "look_ahead_checked": look_ahead_checked,
        "look_ahead_violations": look_ahead_violations,
    }
    if walk_forward_meta:
        meta.update(walk_forward_meta)
    return _summarize(trades, equity_curve, dates, meta)


def _summarize(
    trades: list[dict[str, Any]],
    equity_curve: list[float],
    dates: list[Any],
    meta: dict[str, Any],
) -> dict[str, Any]:
    """Tek metrik modeli — hem tek pencere hem walk-forward aynı hesabı kullanır.

    NET tanımı: ``net_pnl_pct > 0`` olan işlem kazanandır. Brüt ``pnl_pct > 0``
    olan ama komisyon/kayma/spread sonrası net'i negatif olan işlem ASLA
    kazanan sayılmaz (Bölüm 9, madde 2).
    """
    initial_capital = float(meta["initial_capital"])
    commission_pct = float(meta.get("commission_pct", 0.0))
    slippage_pct = float(meta.get("slippage_pct", 0.0))
    spread_pct = float(meta.get("spread_pct", 0.0))
    execution = str(meta.get("execution", EXECUTION_NEXT_CLOSE))

    exits = [t for t in trades if str(t.get("type", "")).startswith("EXIT")]
    gross_pcts = [float(t.get("pnl_pct", 0) or 0) for t in exits]
    net_pcts = [float(t.get("net_pnl_pct", 0) or 0) for t in exits]
    net_amounts = [float(t.get("net_pnl", 0) or 0) for t in exits]
    count = len(exits)

    gross_wins = [v for v in gross_pcts if v > 0]
    net_wins_pct = [v for v in net_pcts if v > 0]
    net_wins_amt = [v for v in net_amounts if v > 0]
    net_losses_amt = [v for v in net_amounts if v < 0]

    win_rate = len(gross_wins) / count if count else 0.0
    net_win_rate = len(net_wins_pct) / count if count else 0.0
    total_net_pnl = sum(net_amounts)
    net_expectancy_pct = sum(net_pcts) / count if count else 0.0
    net_expectancy_amt = total_net_pnl / count if count else 0.0

    # NET kâr faktörü: yalnızca net_pnl kullanılır. Net loss yoksa inf
    # (JSON uyumluluğu için inf korunur; karşılaştırmalar geçerlidir).
    gross_profit = sum(net_wins_amt)
    gross_loss = abs(sum(net_losses_amt))
    if gross_loss > 0:
        net_profit_factor = gross_profit / gross_loss
    elif gross_profit > 0:
        net_profit_factor = float("inf")
    else:
        net_profit_factor = 0.0

    # En kötü 5 işlem — GERÇEK tarih bilgisiyle.
    worst_5 = [
        {
            "date": t.get("date"),
            "bar_index": t.get("bar_index"),
            "reason": t.get("reason"),
            "pnl_pct": t.get("pnl_pct"),
            "net_pnl_pct": t.get("net_pnl_pct"),
            "net_pnl": t.get("net_pnl"),
        }
        for t in sorted(exits, key=lambda x: float(x.get("net_pnl", 0) or 0))[:5]
    ]

    # En uzun NET kayıp serisi (net_pnl_pct < 0); sıfır seriyi sıfırlar.
    streak = longest_loss_streak = 0
    for value in net_pcts:
        if value < 0:
            streak += 1
            longest_loss_streak = max(longest_loss_streak, streak)
        else:
            streak = 0

    eq = pd.Series([initial_capital] + [float(x) for x in equity_curve], dtype=float)
    running_max = eq.cummax()
    drawdown = (eq - running_max) / running_max
    max_dd = float(drawdown.min()) if len(drawdown) else 0.0

    # Günlük (bar bazlı) kayıp — en kötü tek gün, gerçek tarihiyle.
    daily_returns = eq.pct_change().replace([float("inf"), float("-inf")], pd.NA).dropna()
    daily_loss_pct = 0.0
    worst_day_date = ""
    if len(daily_returns):
        worst_pos = int(daily_returns.values.argmin())
        daily_loss_pct = float(daily_returns.iloc[worst_pos]) * 100
        if worst_pos < len(dates):
            worst_day_date = str(dates[worst_pos])

    final_equity = float(meta.get("final_equity", initial_capital))
    net_return_pct = ((final_equity - initial_capital) / initial_capital) * 100
    first_close = float(meta.get("first_close", 0) or 0)
    last_close = float(meta.get("last_close", 0) or 0)
    buy_hold_pct = (last_close / first_close - 1) * 100 if first_close > 0 else 0.0

    years = float(meta.get("years", 1 / 252))
    cagr = (final_equity / initial_capital) ** (1 / years) - 1 if final_equity > 0 else -1.0
    sharpe = sortino = 0.0
    if len(daily_returns) > 2:
        std = float(daily_returns.std())
        if std > 0:
            sharpe = float(daily_returns.mean()) / std * (252 ** 0.5)
        downside = daily_returns[daily_returns < 0]
        dstd = float(downside.std()) if len(downside) > 1 else 0.0
        if dstd > 0:
            sortino = float(daily_returns.mean()) / dstd * (252 ** 0.5)
    calmar = cagr / abs(max_dd) if max_dd else 0.0

    wf_verified = bool(meta.get("walk_forward_verified", False))
    oos_locked = bool(meta.get("oos_params_locked", False))
    la_checked = bool(meta.get("look_ahead_checked", True))
    la_violations = int(meta.get("look_ahead_violations", 0))

    # ASLA otomatik onay yok: net beklenti <=0 ise gerekçeli red; >0 ise bile
    # manuel doğrulama zorunludur (Bölüm 9, madde 7).
    live_approved = False
    if net_expectancy_pct <= 0:
        live_approval_reason = (
            f"Net beklenti {net_expectancy_pct:+.4f}% <= 0; canlı onay verilmez."
        )
    else:
        live_approval_reason = (
            "Net beklenti pozitif olsa bile otomatik canlı onay YOK; "
            "walk-forward + OOS kanıtı ve manuel onay gerekir."
        )

    warnings: list[str] = []
    if not wf_verified:
        warnings.append("Tek pencere (single-window) backtest: walk-forward DOĞRULANMADI.")
    if not oos_locked:
        warnings.append("OOS parametre kilidi doğrulanmadı: eğitim/test ayrımı yok.")
    if not la_checked:
        warnings.append("Sinyal kaynağı look-ahead (nedensellik) açısından doğrulanmadı.")
    if la_violations:
        warnings.append(f"{la_violations} ileriye dönük (future-only) sinyal engellendi.")
    if net_expectancy_pct <= 0:
        warnings.append(live_approval_reason)

    pf = net_profit_factor
    return {
        # --- backward-compatible anahtarlar (değişmedi) ---
        "initial_capital": round(initial_capital, 2),
        "final_equity": round(final_equity, 2),
        "final_equity_exact": float(meta.get("final_equity_exact", final_equity)),
        "total_return_pct": round(net_return_pct, 2),
        "cagr_pct": round(cagr * 100, 2),
        "win_rate_pct": round(win_rate * 100, 2),
        "net_win_rate_pct": round(net_win_rate * 100, 2),
        "net_pnl": round(total_net_pnl, 2),
        "total_net_pnl": round(total_net_pnl, 2),
        "total_trades": count,
        "winning_trades": len(gross_wins),
        "net_winning_trades": len(net_wins_pct),
        "execution": execution,
        "max_drawdown_pct": round(max_dd * 100, 2),
        "sharpe_ratio": round(sharpe, 2),
        "sortino_ratio": round(sortino, 2),
        "calmar_ratio": round(calmar, 2),
        "trades": trades,
        "equity_curve": equity_curve,
        "dates": [str(d) for d in dates],
        "guard_snapshot": meta.get("guard_snapshot"),
        # --- Bölüm 9: doğruluk metrikleri ---
        "net_return_pct": round(net_return_pct, 2),
        "net_return": round(net_return_pct, 2),
        "buy_hold_return_pct": round(buy_hold_pct, 2),
        "buy_hold_return": round(buy_hold_pct, 2),
        "net_vs_buy_hold_pct": round(net_return_pct - buy_hold_pct, 2),
        "net_minus_buy_hold_pct": round(net_return_pct - buy_hold_pct, 2),
        "buy_hold_start_date": str(meta.get("first_date", "")),
        "buy_hold_end_date": str(meta.get("last_date", "")),
        "max_daily_loss_pct": round(daily_loss_pct, 2),
        "daily_loss_pct": round(daily_loss_pct, 2),
        "daily_loss": round(daily_loss_pct, 2),
        "worst_day_date": worst_day_date,
        "trade_count": count,
        "net_profit_factor": round(pf, 4) if math.isfinite(pf) else pf,
        "net_expectancy_pct": round(net_expectancy_pct, 4),
        "net_expectancy": round(net_expectancy_amt, 2),
        "total_commission": round(float(meta.get("total_commission", 0)), 2),
        "total_commission_exact": float(meta.get("total_commission_exact", meta.get("total_commission", 0))),
        "commission_pct": round(commission_pct * 100, 4),
        "slippage_pct": round(slippage_pct * 100, 4),
        "slippage_assumption_pct": round(slippage_pct * 100, 4),
        "slippage_assumption": round(slippage_pct * 100, 4),
        "spread_pct": round(spread_pct * 100, 4),
        "worst_5_trades": worst_5,
        "worst_trades": worst_5,
        "longest_loss_streak": longest_loss_streak,
        "longest_losing_streak": longest_loss_streak,
        "walk_forward_verified": wf_verified,
        "walk_forward_folds": int(meta.get("walk_forward_folds", 0)),
        "oos_params_locked": oos_locked,
        "params_fingerprint": meta.get("params_fingerprint"),
        "fold_params": list(meta.get("fold_params") or []),
        "look_ahead_checked": la_checked,
        "look_ahead_violations": la_violations,
        "live_approved": live_approved,
        "live_approval_reason": live_approval_reason,
        "warnings": warnings,
    }


def walk_forward_folds(
    n: int,
    windows: int = 4,
    purge_bars: int = 90,
    embargo_bars: int = 5,
    min_train: int = 30,
    min_test: int = 20,
) -> list[tuple[int, int, int, int]]:
    """Çakışmayan [train_start, train_end, test_start, test_end) fold'ları.

    train_end ile test_start arasında ``purge + embargo`` bar atlanır; fold'lar
    birbirini kapsamaz. Yetersiz veride boş liste döner — tek fold'a sessizce
    düşülmez (doğrulama modülüyle aynı fail-closed davranış).
    """
    windows = max(int(windows), 2)
    gap = max(int(purge_bars), 0) + max(int(embargo_bars), 0)
    per = n // windows
    min_train = int(min_train)
    min_test = int(min_test)
    if per <= 0:
        return []
    test_len = max(per // 3, min_test)
    train_len = per - gap - test_len
    if train_len < min_train:
        return []
    folds: list[tuple[int, int, int, int]] = []
    for k in range(windows):
        start = k * per
        end = min(start + per, n)
        test_start = start + train_len + gap
        if test_start + min_test > end:
            break
        folds.append((start, start + train_len, test_start, end))
    return folds


def run_walk_forward(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    windows: int = 4,
    purge_bars: int = 90,
    embargo_bars: int = 5,
    min_train: int = 30,
    min_test: int = 20,
    max_hold: int | None = None,
    signal_source_fn: Any | None = None,
    **engine_kwargs: Any,
) -> dict[str, Any]:
    """GERÇEK walk-forward: aynı cfg ile çakışmayan fold'lar üzerinde koşar.

    Parametreler train'de sabitlenir ve testte ASLA yeniden ayarlanmaz; her
    fold'un train/test parmak izi ``fold_params`` içinde yayınlanır. Yalnızca
    >=2 fold gerçekten çalıştıysa ``walk_forward_verified=True`` döner.
    Tüm metrikler tek metre modeli (``_summarize``) üzerinden üretilir.
    """
    risk_cfg = cfg.get("risk", {}) or {}
    bt_cfg = cfg.get("backtest", {}) or {}
    initial = float(risk_cfg.get("initial_capital", 100000))
    fp = _fingerprint(cfg)
    folds = walk_forward_folds(
        len(df), windows, purge_bars, embargo_bars, min_train, min_test
    )

    all_trades: list[dict[str, Any]] = []
    stitched_equity: list[float] = []
    stitched_dates: list[str] = []
    fold_params: list[dict[str, Any]] = []
    fold_results: list[dict[str, Any]] = []
    total_commission = 0.0
    la_checked = True
    la_violations = 0
    bh_factor = 1.0
    first_test_date = ""
    last_test_date = ""
    running = initial

    for number, (tr_s, tr_e, te_s, te_e) in enumerate(folds, 1):
        train, test = df.iloc[tr_s:tr_e], df.iloc[te_s:te_e]
        common = dict(
            max_hold=max_hold, signal_source_fn=signal_source_fn, **engine_kwargs
        )
        train_res = run_backtest(train, cfg, **common)
        test_res = run_backtest(test, cfg, **common)
        fold_params.append({
            "fold": number,
            "train_fp": train_res.get("params_fingerprint"),
            "test_fp": test_res.get("params_fingerprint"),
        })
        for trade in test_res.get("trades", []):
            all_trades.append({**trade, "walk_forward_fold": number})

        eq = [float(x) for x in test_res.get("equity_curve", [])]
        eq_dates = [str(x) for x in test_res.get("dates", [])]
        series = [float(train_res.get("initial_capital", initial))] + eq
        for k, value in enumerate(series[1:]):
            prev = series[k]
            running *= 1.0 + (value / prev - 1.0 if prev else 0.0)
            stitched_equity.append(running)
            stitched_dates.append(eq_dates[k] if k < len(eq_dates) else str(test.index[-1]))

        total_commission += float(test_res.get("total_commission", 0) or 0)
        la_checked = la_checked and bool(test_res.get("look_ahead_checked", True))
        la_violations += int(test_res.get("look_ahead_violations", 0) or 0)
        close = test["Close"].astype(float)
        if len(close) >= 2 and float(close.iloc[0]) > 0:
            bh_factor *= float(close.iloc[-1]) / float(close.iloc[0])
        if not first_test_date and len(test):
            first_test_date = str(test.index[0])
        if len(test):
            last_test_date = str(test.index[-1])
        fold_results.append({
            "fold": number,
            "train_range": f"{str(train.index[0])[:10]} → {str(train.index[-1])[:10]}",
            "test_range": f"{str(test.index[0])[:10]} → {str(test.index[-1])[:10]}",
            "train_trades": int(train_res.get("total_trades", 0) or 0),
            "test_trades": int(test_res.get("total_trades", 0) or 0),
            "test_net_expectancy_pct": test_res.get("net_expectancy_pct", 0),
            "test_net_win_rate_pct": test_res.get("net_win_rate_pct", 0),
            "test_net_pnl": test_res.get("net_pnl", 0),
            "test_max_drawdown_pct": test_res.get("max_drawdown_pct", 0),
            "params_fingerprint": test_res.get("params_fingerprint"),
        })

    verified = len(folds) >= 2
    locked = bool(
        verified and fold_params
        and all(p["train_fp"] == fp == p["test_fp"] for p in fold_params)
    )

    if isinstance(df.index, pd.DatetimeIndex) and first_test_date and last_test_date:
        try:
            days = (pd.Timestamp(last_test_date) - pd.Timestamp(first_test_date)).days
            years = max(days / 365.25, 1 / 365.25)
        except Exception:
            years = max(len(stitched_equity) / 252, 1 / 252)
    else:
        years = max(len(stitched_equity) / 252, 1 / 252)

    meta: dict[str, Any] = {
        "initial_capital": initial,
        "final_equity": running,
        "commission_pct": float(risk_cfg.get("commission_pct", 0.0015) or 0),
        "slippage_pct": float(risk_cfg.get("slippage_pct", 0.0) or 0),
        "spread_pct": float(risk_cfg.get("spread_pct", 0.0) or 0),
        "execution": str(bt_cfg.get("execution", EXECUTION_NEXT_CLOSE)),
        "years": years,
        # buy&hold aynı test pencerelerinde bileşik olarak ölçülür (stitch).
        "first_close": 1.0,
        "last_close": bh_factor,
        "first_date": first_test_date,
        "last_date": last_test_date,
        "total_commission": total_commission,
        "guard_snapshot": None,
        "walk_forward_verified": verified,
        "walk_forward_folds": len(folds),
        "oos_params_locked": locked,
        "params_fingerprint": fp,
        "fold_params": fold_params,
        "look_ahead_checked": la_checked,
        "look_ahead_violations": la_violations,
    }
    result = _summarize(all_trades, stitched_equity, stitched_dates, meta)
    result["fold_results"] = fold_results
    if verified:
        result["warnings"].append(
            f"Walk-forward: {len(folds)} çakışmayan fold (purge={purge_bars}, "
            f"embargo={embargo_bars}); parametreler testte yeniden ayarlanmadı."
        )
    else:
        result["warnings"].append(
            f"Walk-forward DOĞRULANAMADI: {len(folds)} fold üretildi (en az 2 gerekli)."
        )
    return result
