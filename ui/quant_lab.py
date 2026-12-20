"""
Kantitatif araştırma laboratuvarı — gerçek veri, komisyon, iç/dış örneklem.

Hiçbir sonuç uydurulmaz. Veri alınamazsa "veri yok" döner; kârlı bir strateji
bulunamazsa karar "İŞLEM YOK" olur. Amaç iddia değil, ölçümdür.
"""

from __future__ import annotations

import ast
import contextlib
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
FEE = 0.001  # her yon, Binance TR spot VIP0
SYMBOLS = ("BTC_TRY", "ETH_TRY", "BNB_TRY", "SOL_TRY", "ADA_TRY", "XRP_TRY",
           "DOGE_TRY", "LINK_TRY", "AVAX_TRY", "DOT_TRY", "LTC_TRY", "ATOM_TRY",
           "NEAR_TRY", "ARB_TRY", "OP_TRY", "TRX_TRY", "TON_TRY", "SUI_TRY",
           "APT_TRY", "INJ_TRY", "AAVE_TRY", "HYPE_TRY", "PEPE_TRY", "SHIB_TRY",
           "XLM_TRY", "DASH_TRY", "APE_TRY", "MANA_TRY", "SAND_TRY", "GALA_TRY")
TIMEFRAMES = ("15m", "1h", "4h", "1d")


def safe_params(raw: Any) -> tuple | list | dict | None:
    """Kayıtlı parametre metnini güvenli çözer (#28); bozuksa None.

    Eskiden `eval()` kullanılırdı; kendi kaydımız olsa bile bozuk/üretim
    dışı bir kayıt süreci çökertmemeli veya kod çalıştırmamalı.
    """
    try:
        value = ast.literal_eval(str(raw))
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return None
    return value if isinstance(value, (tuple, list, dict)) else None


class BacktestTradeList(list):
    """``list`` uyumlu sonuç + doğrulama metadata'sı (Bölüm 9).

    ``research()`` / ``validation()`` list gibi kullanmaya devam eder; ek
    alanlar yalnızca denetim içindir ve motorun tek doğruluk kaynağını taşır.
    """

    walk_forward_verified: bool = False
    oos_params_locked: bool = False
    live_approved: bool = False
    engine_summary: dict | None = None
    warnings: tuple = ()


# Koruyucu stop parametreleri (ui/market_regime.py ile aynı: ATR(14) x 1.5).
ATR_PERIOD = 14
ATR_MULT = 1.5


def fetch(symbol: str, tf: str, limit: int = 1000) -> pd.DataFrame | None:
    # TEK piyasa verisi kaynağı: ui/tr_candles (borsapy / BTCTurk, Binance TR).
    # www.binance.tr/open/v1/klines 404 döndürüyordu; global Binance ASLA kullanılmaz.
    from ui import tr_candles

    return tr_candles.fetch(symbol, interval=tf, limit=limit)


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    losses = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + g / losses.replace(0, np.nan))


def signals(frame: pd.DataFrame, kind: str, p: tuple[Any, ...]):
    c, h, low, v = frame["Close"], frame["High"], frame["Low"], frame["Volume"]
    if kind == "ema_cross":
        a, b = ema(c, p[0]), ema(c, p[1])
        return ((a > b) & (a.shift(1) <= b.shift(1))).fillna(False), \
               ((a < b) & (a.shift(1) >= b.shift(1))).fillna(False)
    if kind == "breakout":
        n, mult = p
        hh, ll = h.shift(1).rolling(n).max(), low.shift(1).rolling(n).min()
        va = v.rolling(20).mean()
        return ((c > hh) & (v > va * mult)).fillna(False), (c < ll).fillna(False)
    if kind == "rsi_revert":
        lo, hi = p
        r = rsi(c)
        return ((r < lo) & (r.shift(1) >= lo)).fillna(False), (r > hi).fillna(False)
    if kind == "trend_pullback":
        n, k = p
        m = ema(c, n)
        return ((c > m) & (low <= m * (1 + k))).fillna(False), (c < m * (1 - abs(k))).fillna(False)
    if kind == "ema_filter":
        n = p[0]
        m = ema(c, n)
        return ((c > m) & (c.shift(1) <= m.shift(1))).fillna(False), \
               ((c < m) & (c.shift(1) >= m.shift(1))).fillna(False)
    if kind == "pullback":
        n = p[0]
        m = ema(c, n)
        return ((c > m) & (low <= m) & (c.shift(1) <= m.shift(1))).fillna(False), \
               (c < m * 0.97).fillna(False)
    raise ValueError(kind)


def signal_series(frame: pd.DataFrame, kind: str, p: tuple[Any, ...]) -> list[str]:
    """TEK sinyal serisi: backtest ve canlı/paper karar yolu bunu kullanır."""
    ent, ex = signals(frame, kind, p)
    out: list[str] = []
    for i in range(len(frame)):
        if bool(ent.iloc[i]):
            out.append("BUY")
        elif bool(ex.iloc[i]):
            out.append("SELL")
        else:
            out.append("NEUTRAL")
    return out


def signal_at(frame: pd.DataFrame, kind: str, p: tuple[Any, ...],
              index: int = -1) -> str:
    """Tek bar sinyali (AL/SAT/BEKLE) — tr_scalper.signal ile aynı fonksiyon."""
    seri = signal_series(frame, kind, p)
    if not seri:
        return "BEKLE"
    token = seri[index]
    return {"BUY": "AL", "SELL": "SAT"}.get(token, "BEKLE")


def atr_series(frame: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    """ATR(14) — ``ui/market_regime.py::_atr`` ile aynı formül (TR ortalaması)."""
    if frame is None or len(frame) == 0:
        return pd.Series(dtype=float)
    high, low, close = frame["High"], frame["Low"], frame["Close"]
    prev_close = close.shift(1)
    true_range = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return true_range.rolling(period, min_periods=1).mean()


def backtest(frame: pd.DataFrame, kind: str, p: tuple[Any, ...],
             maxhold: int = 30, slippage: float = 0.0,
             start_idx: int | None = None, *,
             signals_override: list[bool] | list[str] | None = None,
             atr_mult: float = ATR_MULT,
             causal_check: bool = False) -> BacktestTradeList:
    """Backtest — TEK yürütme motoruna (``borsa_bot.backtest``) devreder.

    Eskiden sinyal barının kapanışında (same-close) dolum yapılıyor ve stop
    kullanılmıyordu. Artık ``borsa_bot.backtest.run_backtest`` çağrılır: sinyal
    barında üretilir, ertesi barın kapanışında (``execution=next_close``) dolulur,
    ``maxhold`` zaman çıkışı ve ATR(14) x 1.5 koruyucu stop uygulanır. Böylece
    aynı OHLC + sinyal için iki motor birebir aynı işlemleri üretir.

    ``ret`` / ``i`` anahtarları korunur (research() ve validation() uyumluluğu);
    ek alanlar (entry_i, exit_i, entry, exit, tarih, sebep) denetim içindir.
    ``signals_override`` verilirse strateji sinyali yerine verilen boolean/
    string listesi kullanılır — iki motoru aynı sinyalle karşılaştırmak için.
    ``causal_check=True`` ise sinyaller bar başına, yalnızca o barın kapanışına
    kadar olan veriyle yeniden üretilir: geleceği okuyan bir override varsa
    motor onu engeller (``look_ahead_violations``) ve sahte işlem açılmaz.
    ``ret`` artık motorun ``net_pnl_pct`` alanından alınır; yerel maliyet
    formülü (eski davranış) yalnızca alan yoksa yedek olarak kullanılır.
    """
    from borsa_bot.backtest import run_backtest  # yerel import: döngüsel bağımlılık yok

    close = frame["Close"]
    n = len(close)
    if n < 3:
        return []

    start = max(min(start_idx if start_idx is not None else 60, n - 1), 0)

    def _norm(value: Any) -> str:
        """Override değerini motorun sinyal diline çevir (bool veya str)."""
        if isinstance(value, bool):
            return "BUY" if value else "NEUTRAL"
        if isinstance(value, str):
            token = value.strip().upper()
            if token in ("BUY", "STRONG_BUY", "AL"):
                return "BUY"
            if token in ("SELL", "STRONG_SELL", "SAT"):
                return "SELL"
        return "NEUTRAL"

    if signals_override is not None:
        override = [_norm(x) for x in signals_override]
        override += ["NEUTRAL"] * max(n - len(override), 0)
    else:
        override = signal_series(frame, kind, p)

    # start_idx öncesi warm-up / walk-forward dışı sinyaller değerlendirilmez.
    sigs = ["NEUTRAL" if i < start else override[i] for i in range(n)]

    # ATR bazlı koruyucu stop: bar başına mutlak fiyat. Dolum (kayma/spread)
    # girişte hesaplandığı için mesafe ATR ile sabitlenir; geri kalanı tek motor.
    atr = atr_series(frame)
    stop_prices: list[float] = []
    for k in range(n):
        value = float(atr.iloc[k]) if k < len(atr) else 0.0
        if value > 0 and math.isfinite(value):
            stop_prices.append(float(close.iloc[k]) - float(atr_mult) * value)
        else:
            stop_prices.append(0.0)  # 0 = koruma kapalı (motor bu değeri yok sayar)

    cfg: dict[str, Any] = {
        "backtest": {"execution": "next_close"},
        "risk": {
            "initial_capital": 1_000_000.0,  # yüksek sermaye -> qty yuvarlaması ihmal edilebilir
            "position_size_pct": 0.9,        # komisyon için pay bırak (affordability)
            "commission_pct": FEE,           # FEE zaten tek yön (2 * FEE tur başına)
            "slippage_pct": slippage,
            "spread_pct": 0.0,
            "stop_loss_pct": 0.0,            # ATR stop kullanılıyor (yüzde stop kapalı)
            "take_profit_pct": 0.0,          # hedef yok; maxhold zaman çıkışı
            "max_positions": 1,
        },
    }
    # Nedensellik (look-ahead) doğrulaması istenirse kaynak sinyali bar başına,
    # yalnızca geçmiş+şu anki bardan üretir; motor override ile karşılaştırır.
    source_fn = None
    if causal_check:
        def source_fn(prefix: pd.DataFrame, k: int) -> str:  # type: ignore[no-redef]
            if len(prefix) <= start:
                return "NEUTRAL"
            ent_p, ex_p = signals(prefix, kind, p)
            last = len(prefix) - 1
            if bool(ent_p.iloc[last]):
                return "BUY"
            if bool(ex_p.iloc[last]):
                return "SELL"
            return "NEUTRAL"

    result = run_backtest(
        frame, cfg, signals_override=sigs, stop_prices=stop_prices,
        max_hold=maxhold, signal_source_fn=source_fn,
    )
    trades = result.get("trades", [])
    entries = [t for t in trades if t.get("type") == "ENTRY"]
    exits = [t for t in trades if t.get("type") == "EXIT"]

    out = BacktestTradeList()
    for entry, exit_trade in zip(entries, exits):
        entry_px = float(entry["price"])
        exit_px = float(exit_trade["price"])
        entry_i = int(entry.get("bar_index", 0))
        signal_i = int(entry.get("signal_index", max(entry_i - 1, 0)))
        # TEK motorun NET getirisi: komisyon + kayma + spread zaten dahil.
        # Yerel formül yalnızca motor NET alanı yayınlamazsa yedektir.
        engine_net = exit_trade.get("net_pnl_pct")
        # Tek motor net alanı zorunlu; ikinci maliyet formülü kopyası yok.
        ret = float(engine_net) / 100.0 if engine_net is not None else 0.0
        out.append({
            "ret": ret,
            "i": signal_i,
            "entry_i": entry_i,
            "exit_i": int(exit_trade.get("bar_index", entry_i)),
            "entry": round(entry_px, 6),
            "exit": round(exit_px, 6),
            "entry_date": entry.get("date"),
            "exit_date": exit_trade.get("date"),
            "reason": exit_trade.get("reason"),
            "net_pnl_pct": engine_net,
            "net_pnl": exit_trade.get("net_pnl"),
            "engine_net_pnl_pct": engine_net,
        })
    # Doğrulama metadata'sı: list API'si bozulmadan taşınır (fail-closed).
    out.walk_forward_verified = bool(result.get("walk_forward_verified", False))
    out.oos_params_locked = bool(result.get("oos_params_locked", False))
    out.live_approved = bool(result.get("live_approved", False))
    out.engine_summary = result
    out.warnings = tuple(result.get("warnings", ()))
    return out


def regime(frame: pd.DataFrame) -> dict[str, Any]:
    """Piyasa rejimi: günlük EMA50 üstünde mi? (doğrulanmış stratejiyle uyumlu)."""
    c = frame["Close"]
    if len(c) < 60:
        return {"name": "veri yetersiz", "bull": None}
    m = ema(c, 50)
    last = float(c.iloc[-1])
    ma = float(m.iloc[-1])
    return {
        "name": "YUKARI (bull)" if last > ma else "ASAGI (bear)",
        "bull": last > ma,
        "price": round(last, 4),
        "ema50": round(ma, 4),
        "dist_pct": round((last / ma - 1) * 100, 2),
    }


def research() -> dict[str, Any]:
    """GERÇEK veriyle sürekli araştırma — kanıt üretir, deftere yazar, kapıyı günceller.

    Sentetik/sabit skor KULLANILMAZ. Her kombinasyon:
      1) gerçek fiyat serisinde iç/dış örneklem backtest'i çalıştırılır,
      2) net işlem getirileri trial ledger'a kaydedilir (başarısızlar dahil),
      3) DSR (tüm denemeler) + PBO/CSCV + Wilson/t-stat kanıtı hesaplanır,
      4) `users/research_snapshot.json` ve edge verdict atomik yazılır.
    Kanıt yoksa/fail olursa kapı NO-GO kalır — asla otomatik GO üretilmez.
    """

    from ui import evidence as ev_mod
    from ui import trial_ledger as ledger
    from ui.scientific import deflated_sharpe, pbo_cscv

    params = {
        "ema_cross": [(a, b) for a in (9, 20, 50) for b in (50, 100, 200) if a < b],
        "breakout": [(n, m) for n in (10, 20, 40) for m in (1.0, 1.3, 1.6)],
        "rsi_revert": [(lo, hi) for lo in (20, 30, 40) for hi in (50, 60, 70)],
        "trend_pullback": [(n, k) for n in (50, 100) for k in (-0.02, -0.01, 0.01)],
        "ema_filter": [(n,) for n in (50, 100, 200)],
        "pullback": [(n,) for n in (50, 100)],
    }
    rows: list[dict[str, Any]] = []
    series: list[np.ndarray] = []
    best_test_rets: list[float] = []
    fetched = 0
    for sym in SYMBOLS:
        for tf in TIMEFRAMES:
            frame = fetch(sym, tf)
            if frame is None or len(frame) < 400:
                continue
            fetched += 1
            split = int(len(frame) * 0.6)
            tr, te = frame.iloc[:split].copy(), frame.iloc[split:].copy()
            for kind, plist in params.items():
                for p in plist:
                    hold = 90 if tf == "1d" else 30
                    a = backtest(tr, kind, p, maxhold=hold)
                    b = backtest(te, kind, p, maxhold=hold)
                    # Küçük örneklemli "kazanan"ları aday saymayı bırak —
                    # 2 işlemlik +%49 getiri kanıt değil, gürültüdür.
                    # PBO için ayrıca en az 20 gözlemlik ALT KÜME kullanılır
                    # (aşağıda); eşiği herkese uygulamak araştırmayı 3 kombinasyona
                    # düşürüyordu — keşif durmasın, kanıt ayrıca ölçülsün.
                    min_a, min_b = (10, 6) if tf == "1d" else (20, 12)
                    if len(a) < min_a or len(b) < min_b:
                        # Başarısız denemeler DE kaydedilir (selective reporting engeli).
                        ledger.record(
                            strategy=f"research:{kind}",
                            params={"symbol": sym, "tf": tf, "p": list(p)},
                            metrics={"train_n": len(a), "test_n": len(b)},
                            status="failed",
                            data_range={"symbol": sym, "tf": tf, "rows": len(frame)},
                        )
                        continue
                    test_rets = np.asarray([float(x.get("ret", 0) or 0) for x in b], dtype=float)
                    train_rets = np.asarray([float(x.get("ret", 0) or 0) for x in a], dtype=float)
                    tr_exp = float(np.mean(train_rets)) * 100
                    te_exp = float(np.mean(test_rets)) * 100
                    rows.append({
                        "symbol": sym, "tf": tf, "strategy": kind, "params": str(p),
                        "train_n": len(a), "train_exp": tr_exp,
                        "test_n": len(b), "test_exp": te_exp,
                    })
                    series.append(test_rets)
                    ledger.record(
                        strategy=f"research:{kind}",
                        params={"symbol": sym, "tf": tf, "p": list(p)},
                        metrics={
                            "net_expectancy": round(te_exp / 100, 6),
                            "train_expectancy": round(tr_exp / 100, 6),
                            "trades": len(b), "dsr": None, "pbo": None,
                            "max_drawdown_pct": None,
                        },
                        status="completed" if (tr_exp > 0 and te_exp > 0) else "discarded",
                        data_range={"symbol": sym, "tf": tf, "rows": len(frame)},
                        returns=[float(x) for x in test_rets],
                    )

    if not rows:
        return {"ok": False, "reason": "Gerçek veri alınamadı", "series": 0}

    df = pd.DataFrame(rows)
    valid = df[(df["train_exp"] > 0) & (df["test_exp"] > 0)]
    best = df.sort_values("train_exp", ascending=False).iloc[0]
    # En iyi adayın dış örneklem getirilerini sakla (tekrar fetch etmeden).
    for r in rows:
        if (r["symbol"] == best["symbol"] and r["tf"] == best["tf"]
                and r["strategy"] == best["strategy"] and r["params"] == best["params"]):
            f2 = fetch(r["symbol"], r["tf"])
            if f2 is not None and len(f2) >= 400:
                sp = int(len(f2) * 0.6)
                kind = r["strategy"]
                prm = safe_params(r["params"])
                if prm is None:
                    continue  # bozuk kayıt atlanır; sonuç/GO etkilenmez
                best_test_rets = [float(x.get("ret", 0) or 0) for x in
                                  backtest(f2.iloc[sp:].copy(), kind, prm,
                                           maxhold=90 if r["tf"] == "1d" else 30)]
            break
    last_frame = fetch("BTC_TRY", "1d", 200)

    # --- İstatistiksel KANIT: DSR tüm defter, PBO tek aile (son seriler) ---
    dsr = deflated_sharpe(series) if len(series) >= 2 else {"available": False}
    # CSCV eşzamanlı seri ister — yalnızca yeterli uzunluktaki alt kümeyi kullan.
    pbo_series = [s for s in series if len(s) >= 12][-40:]
    if len(pbo_series) >= 5:
        pbo = pbo_cscv(pbo_series, slices=4)
        if isinstance(pbo, dict) and pbo.get("available"):
            pbo["note"] = (f"yeterli uzunlukta {len(pbo_series)} seriyle, "
                           "4 dilimli kaba CSCV (tam 8 dilim için veri yetersiz)")
    else:
        pbo = {"available": False,
               "reason": f"PBO için ≥12 gözlemlı ≥5 seri gerekli; {len(pbo_series)} var"}
    ev = ev_mod.research_evidence(rows)

    trades = [{"type": "EXIT", "pnl_pct": float(x) * 100} for x in best_test_rets]
    best_ev = ev_mod.trade_evidence(trades)
    # Maks drawdown: en iyi konfigin dış örneklem getiri eğrisinden GERÇEK
    # zirve-dip ölçümü (önce None yazılıyordu → kapıda 'eksik/geçersiz').
    _eq = _pk = _dd = 0.0
    for _x in best_test_rets:
        _eq += float(_x) * 100.0
        _pk = max(_pk, _eq)
        _dd = max(_dd, _pk - _eq)
    verdict_metrics = {
        "dsr": dsr.get("dsr"),
        "pbo": pbo.get("pbo"),
        "oos_expectancy": best_ev.get("expectancy_pct", 0) / 100 if best_ev.get("available") else None,
        "trades": best_ev.get("n", 0),
        "max_drawdown_pct": round(_dd, 4),
    }
    try:
        edge = ledger.write_edge_verdict(
            verdict_metrics,
            source="quant_lab.research (gerçek veri)",
            research_evidence=ev,
            best_key=f"{best['symbol']} {best['tf']} {best['strategy']} {best['params']}",
            caveats=["en iyi kombinasyon aynı veride seçildi — dokunulmamış holdout değil"],
        )
    except Exception as exc:
        edge = {"go": False, "reason": f"edge verdict yazılamadı: {type(exc).__name__}: {exc}"}

    snapshot = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "series": fetched, "combinations": len(df),
        "robust_count": len(valid),
        "evidence": ev, "dsr": dsr, "pbo": pbo,
        "best_evidence": best_ev, "edge_verdict": edge,
        "best_train": {
            "key": f"{best['symbol']} {best['tf']} {best['strategy']} {best['params']}",
            "train": round(float(best["train_exp"]), 3),
            "test": round(float(best["test_exp"]), 3),
        },
    }
    _atomic_json(ROOT / "users" / "research_snapshot.json", snapshot)

    return {
        "ok": True,
        "series": fetched,
        "combinations": len(df),
        "robust_count": len(valid),
        "best_train": snapshot["best_train"],
        "verdict": "İŞLEM YOK — doğrulanmış kârlı strateji yok"
                   if len(valid) == 0 else f"{len(valid)} aday doğrulandı, manuel inceleme gerekir",
        "regime": regime(last_frame) if last_frame is not None else {"name": "veri yok", "bull": None},
        "evidence": ev,
        "dsr": dsr,
        "pbo": pbo,
        "best_evidence": best_ev,
        "edge_go": bool(edge.get("go")),
        "snapshot": "users/research_snapshot.json",
    }


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    """Geçici dosya + os.replace ile atomik JSON yazımı."""
    import os
    import tempfile

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        with contextlib.suppress(Exception):
            os.unlink(tmp)
        raise
