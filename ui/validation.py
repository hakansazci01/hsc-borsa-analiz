"""
Strateji doğrulama laboratuvarı (vectorbt esinli).

- Walk-forward: veriyi ardışık eğitim/test pencerelerine bölüp, aynı kuralın
  görülmemiş dönemlerdeki performansını ölçer (parametre fitting yok; kural
  sabit, dönemler değişir).
- Parametre duyarlılığı: eşik/ağırlık ızgarasında sonuçları hesaplayıp
  "tek bir sihirli ayar"a mı yoksa geniş bir platoya mı dayandığını gösterir.

Hızlı backtest sayesinde (O(n)) bu hesaplar etkileşimli olarak çalışır.
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from borsa_bot.backtest import run_backtest
from borsa_bot.indicators import add_cross_flags, compute_indicators

# Stratejinin azami elde tutuş süresi (gün). Etiket sızıntısını önlemek için
# purge bu değerin ALTINA asla inmez (variables only, emir/state değiştirmez).
MAXHOLD = 90
WARMUP = 60  # gösterge (EMA50 vb.) ısınması için fold öncesi bar sayısı


def _prepare(df: pd.DataFrame, indicators: dict[str, Any]) -> pd.DataFrame:
    return add_cross_flags(compute_indicators(df, indicators))


def _bt_config(
    weights: Any, thresholds: Any, risk: Any, backtest: Any, guards: Any
) -> dict[str, Any]:
    return {
        "signal_weights": dict(weights),
        "signal_thresholds": dict(thresholds),
        "risk": dict(risk),
        "backtest": dict(backtest),
        "guards": dict(guards or {}),
    }


def purged_folds(
    n: int,
    windows: int = 4,
    purge_bars: int = MAXHOLD,
    embargo_bars: int = 5,
    min_train: int = 30,
    min_test: int = 20,
    maxhold: int = MAXHOLD,
) -> list[tuple[int, int, int, int]]:
    """ÇAKIŞMAYAN (non-overlapping) walk-forward fold'ları üretir.

    Her fold zaman çizelgesi:
        [train_start, train_end) | PURGE | EMBARGO | [test_start, test_end)

    - Fold'lar birbirini KAPSAMAZ: k'ncı fold yalnızca k'ncı bloğu kullanır.
      Böylece bir test barı başka bir fold'un eğitimine asla girmez.
    - train_end ile test_start arasında ``purge_bars + embargo_bars`` bar
      sessizce ATLANIR (etiket sızıntısı / üst üste binen pozisyon engeli).
    - Dönen indeksler 0 tabanlı ve ``end`` hariçtir (pandas iloc uyumlu).

    Yetersiz veride boş liste döner; asla tek fold'a sessizce düşülmez.
    """
    windows = max(int(windows), 2)
    purge_bars = max(int(purge_bars), int(maxhold), 0)  # purge ASLA maxhold altında değil
    embargo_bars = max(int(embargo_bars), 0)
    gap = purge_bars + embargo_bars
    per = n // windows
    if per <= 0:
        return []
    test_len = max(per // 3, min_test)
    train_len = per - gap - test_len
    if train_len < min_train:
        return []
    folds: list[tuple[int, int, int, int]] = []
    for k in range(windows):
        block_start = k * per
        block_end = min(block_start + per, n)
        test_start = block_start + train_len + gap
        if test_start + min_test > block_end:
            break
        folds.append((block_start, block_start + train_len, test_start, block_end))
    return folds


def _net_metrics(result: dict[str, Any], since_date: Any = None) -> dict[str, Any]:
    """Backtest sonucundan YALNIZCA maliyet sonrası (net) metrikleri çıkarır.

    ``win_rate_pct`` (gross) asla kullanılmaz; ``net_pnl_pct`` / ``net_pnl``
    üzerinden kazanma, beklenti ve toplam net kâr hesaplanır.
    """
    exits = [t for t in (result.get("trades") or [])
             if str(t.get("type", "")).startswith("EXIT")]
    if since_date is not None:
        cutoff = str(since_date)[:10]
        exits = [t for t in exits if str(t.get("date", ""))[:10] >= cutoff]
    n = len(exits)
    net = [float(t.get("net_pnl_pct", 0) or 0) for t in exits]
    net_pnl = sum(float(t.get("net_pnl", 0) or 0) for t in exits)
    return {
        "trades": n,
        "net_win_pct": round(100 * sum(1 for x in net if x > 0) / n, 2) if n else 0.0,
        "net_expectancy_pct": round(float(np.mean(net)), 4) if n else 0.0,
        "total_net_pnl": round(net_pnl, 2),
        "total_return_pct": result.get("total_return_pct", 0),
        "max_drawdown_pct": result.get("max_drawdown_pct", 0),
    }


def _training_gate(train_frame: pd.DataFrame) -> str:
    """Gate metnini YALNIZCA eğitim verisinden türetir (look-ahead YOK).

    Canlı ``check_gate.run`` çağrılmaz: hem ağ/canlı state kullanır hem de
    tüm verinin son kapanışını (geleceği) sızdırırdı. Burada rejim, eğitim
    penceresinin sonuna kadar olan veriyle deterministik olarak hesaplanır.
    """
    from ui import quant_lab

    close = train_frame["Close"]
    if len(close) < 51:
        return "20-CHECK GATE: eğitim verisi EMA50 için yetersiz"
    ema50 = float(quant_lab.ema(close, 50).iloc[-1])
    last = float(close.iloc[-1])
    if ema50 <= 0:
        return "20-CHECK GATE: EMA50 geçersiz"
    dist = (last / ema50 - 1) * 100
    regime = "YUKARI" if last > ema50 else "ASAGI"
    return (f"20-CHECK GATE (eğitim sonu, gelecek veri YOK): rejim={regime} · "
            f"Close {last:.2f} / EMA50 {ema50:.2f} · mesafe {dist:+.2f}%")


def _reason(tr: dict[str, Any], te: dict[str, Any]) -> str:
    """'Neden' metnini sabit anlatı değil, ÖLÇÜLEN metriklerden üretir."""
    if tr["islem"] == 0:
        return (f"Eğitimde 0 sinyal üretildi; kural eğitim aralığında hiç tetiklenmedi. "
                f"Test sonucunun anlamı yok (test işlem={te['islem']}).")
    if te["islem"] == 0:
        return (f"Eğitimde {tr['islem']} sinyal varken testte 0 işlem: giriş koşulu "
                f"test aralığında tetiklenmedi (net getiri {te['getiri_pct']:+.2f}%).")
    verdict = ("maliyet sonrası POZİTİF" if te["net_exp"] > 0
               else "maliyet sonrası kanıt YOK")
    return (f"Test: {te['islem']} işlem · net beklenti {te['net_exp']:+.3f}%/işlem · "
            f"net kazanma %{te['net_kazanma']:.1f} · net toplam {te['getiri_pct']:+.2f}% "
            f"→ {verdict}.")


def crypto_walk_forward(
    df: pd.DataFrame,
    windows: int = 4,
    purge_bars: int = MAXHOLD,
    embargo_bars: int = 5,
    maxhold: int = MAXHOLD,
) -> tuple[dict[str, Any], ...]:
    """MEVCUT kripto stratejisiyle, sızıntısız walk-forward (yeni strateji YOK).

    Günlük EMA50 pullback (quant_lab "pullback", (50,)) + slippage %0,5
    (quant_lab.backtest) + eğitim-verisinden türetilen 20-CHECK GATE özeti.

    Düzeltmeler:
    * Gate artık TÜM verinin son kapanışını değil, fold'un eğitim penceresini
      kullanır (look-ahead kaldırıldı; canlı gate/ağ çağrısı yok).
    * Fold'lar çakışmaz: her fold ayrı blok + purge + embargo kullanır.
    * purge >= maxhold (90) zorunlu; yetersiz veride sessizce 1 fold'a düşülmez.
    * Tüm getiri/kazanma rakamları NET (komisyon + slippage sonrası).
    * 'Neden' metni ölçülen metriklerden türetilir.
    """
    from ui import quant_lab

    maxhold = max(int(maxhold), 1)
    purge_bars = max(int(purge_bars), maxhold)  # purge ASLA maxhold'un altında değil
    n = len(df)
    folds = purged_folds(n, windows, purge_bars, embargo_bars)
    slip = 0.005  # mevcut backtest slippage modeli (%0,5)
    rows: list[dict[str, Any]] = []

    def window_stats(upto: int, start: int) -> dict[str, Any]:
        # Gösterge durumu yalnızca 'upto'ya kadar olan veriden hesaplanır;
        # sinyaller 'start' indeksinden itibaren değerlendirilir (gelecek YOK).
        frame = df.iloc[:upto]
        trades = quant_lab.backtest(
            frame, "pullback", (50,), maxhold=maxhold,
            slippage=slip, start_idx=start,
        )
        # quant_lab.backtest getirisi zaten 2*FEE ve slippage düşülmüş NET getiri.
        rets = [float(x["ret"]) for x in trades]
        return {
            "islem": len(trades),
            "getiri_pct": round(float(sum(rets)) * 100, 2),
            "net_exp": round(float(np.mean(rets)) * 100, 4) if rets else 0.0,
            "net_kazanma": round(100 * sum(1 for r in rets if r > 0) / len(rets), 1)
                           if rets else 0.0,
        }

    for k, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
        tr = window_stats(tr_e, tr_s)
        te = window_stats(te_e, te_s)
        gate_txt = _training_gate(df.iloc[:tr_e])  # yalnızca eğitim verisi
        rows.append({
            "Pencere": k + 1,
            "Eğitim aralığı": f"{str(df.index[tr_s])[:10]} → {str(df.index[tr_e - 1])[:10]}",
            "Eğitim sonu": str(df.index[tr_e - 1])[:10],
            "Test aralığı": f"{str(df.index[te_s])[:10]} → {str(df.index[te_e - 1])[:10]}",
            "Eğitim işlem": tr["islem"],
            "Eğitim getiri %": tr["getiri_pct"],
            "Test işlem": te["islem"],
            "Test getiri %": te["getiri_pct"],
            "Test kazanma %": te["net_kazanma"],       # NET (gross değil)
            "Test net beklenti %": te["net_exp"],
            "20-CHECK GATE": gate_txt,
            "Purge": purge_bars,
            "Embargo": embargo_bars,
            "Maxhold": maxhold,
            "Slippage %": slip * 100,
            "Neden": _reason(tr, te),
        })

    if len(rows) >= 2:
        # Fold stabilitesi — "karlılık" değil, tutarlılık kontrolü (NET metriklerle).
        diffs = [abs(float(r["Eğitim getiri %"]) - float(r["Test getiri %"]))
                 for r in rows]
        counts = [int(r["Test işlem"]) for r in rows]
        spread = max(diffs)
        count_ratio = (max(counts) + 1) / (min(counts) + 1) if counts else 1.0
        stable = spread <= 10.0 and count_ratio <= 3.0
        for r in rows:
            r["Stabilite"] = ("STABİL" if stable else
                              f"DENGESİZ (net getiri farkı %{spread:.1f}, işlem oranı {count_ratio:.1f}x)")
    return tuple(rows)


def _walk_forward_rows(
    df: pd.DataFrame,
    indicators: Any,
    weights: Any,
    thresholds: Any,
    risk: Any,
    backtest_cfg: Any,
    guards: Any,
    windows: int = 4,
    purge_bars: int = MAXHOLD,
    embargo_bars: int = 5,
) -> tuple[dict[str, Any], ...]:
    """Walk-forward çekirdeği (cache'siz, test edilebilir).

    Göstergeler TÜM veri üzerinde TEK SEFER hesaplanıp dilimlenmez; her fold
    için yalnızca o fold'un test sonuna kadar olan veriden yeniden hesaplanır.
    """
    n = len(df)
    purge_bars = max(int(purge_bars), MAXHOLD)
    folds = purged_folds(n, windows, purge_bars, embargo_bars)
    cfg = _bt_config(weights, thresholds, risk, backtest_cfg, guards)
    rows: list[dict[str, Any]] = []

    for k, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
        # Eğitim ve test göstergeleri ayrı ayrı, yalnızca kendi verileriyle üretilir.
        train = _prepare(df.iloc[:tr_e], dict(indicators)).iloc[tr_s:tr_e]
        test = _prepare(df.iloc[:te_e], dict(indicators)).iloc[
            max(tr_s, te_s - WARMUP):te_e
        ]
        in_sample = run_backtest(train, cfg, max_hold=MAXHOLD)
        out_sample = run_backtest(test, cfg, max_hold=MAXHOLD)
        tr = _net_metrics(in_sample, df.index[tr_s])
        te = _net_metrics(out_sample, df.index[te_s])
        rows.append({
            "Pencere": k + 1,
            "Eğitim sonu": str(df.index[tr_e - 1])[:10],
            "Test aralığı": f"{str(df.index[te_s])[:10]} → {str(df.index[te_e - 1])[:10]}",
            "Purge": purge_bars,
            "Embargo": embargo_bars,
            "Eğitim getiri %": tr["total_return_pct"],
            "Test getiri %": te["total_return_pct"],
            "Test işlem": te["trades"],
            "Test kazanma %": te["net_win_pct"],        # NET
            "Test net beklenti %": te["net_expectancy_pct"],
            "Test net kâr": te["total_net_pnl"],
            "Test max düşüş %": te["max_drawdown_pct"],
        })
    return tuple(rows)


@st.cache_data(ttl="1h", max_entries=20, show_spinner=False)
def walk_forward(
    df: pd.DataFrame,
    indicators: Any,
    weights: Any,
    thresholds: Any,
    risk: Any,
    backtest_cfg: Any,
    guards: Any,
    windows: int = 4,
    purge_bars: int = MAXHOLD,
    embargo_bars: int = 5,
) -> tuple[dict[str, Any], ...]:
    """Ardışık, çakışmayan dönemlerde eğitim/test performansını karşılaştırır."""
    return _walk_forward_rows(
        df, indicators, weights, thresholds, risk, backtest_cfg, guards,
        windows, purge_bars, embargo_bars,
    )


@st.cache_data(ttl="1h", max_entries=20, show_spinner=False)
def parameter_sensitivity(
    df: pd.DataFrame,
    indicators: Any,
    weights: Any,
    thresholds: Any,
    risk: Any,
    backtest_cfg: Any,
    guards: Any,
    buy_grid: tuple[float, ...] = (1.0, 1.5, 2.0, 2.5, 3.0),
    weight_scales: tuple[float, ...] = (0.5, 1.0, 1.5),
) -> tuple[dict[str, Any], ...]:
    """Eşik ve ağırlık ızgarasında getiriyi hesaplar (aşırı uyum kontrolü)."""
    prepared = _prepare(df, dict(indicators))
    rows: list[dict[str, Any]] = []
    base_thresholds = dict(thresholds)
    base_weights = dict(weights)

    for buy in buy_grid:
        for scale in weight_scales:
            th = {**base_thresholds, "buy": float(buy)}
            wt = {k: float(v) * scale for k, v in base_weights.items()}
            cfg = _bt_config(wt, th, risk, backtest_cfg, guards)
            result = run_backtest(prepared, cfg, max_hold=MAXHOLD)
            rows.append({
                "AL eşiği": float(buy),
                "Ağırlık çarpanı": float(scale),
                "Getiri %": result.get("total_return_pct", 0),
                "İşlem": result.get("total_trades", 0),
                "Kazanma %": result.get("net_win_rate_pct", result.get("win_rate_pct", 0)),
            })
    return tuple(rows)


@st.cache_data(ttl="1h", max_entries=20, show_spinner=False)
def grid_trials(
    df: pd.DataFrame,
    indicators: Any,
    weights: Any,
    thresholds: Any,
    risk: Any,
    backtest_cfg: Any,
    guards: Any,
    buy_grid: tuple[float, ...] = (1.0, 1.5, 2.0, 2.5, 3.0),
    weight_scales: tuple[float, ...] = (0.5, 1.0, 1.5),
) -> tuple[np.ndarray, ...]:
    """Parametre ızgarasındaki her denemenin günlük getiri dizisi (DSR/PBO için)."""
    prepared = _prepare(df, dict(indicators))
    trials: list[np.ndarray] = []
    base_thresholds = dict(thresholds)
    base_weights = dict(weights)
    for buy in buy_grid:
        for scale in weight_scales:
            th = {**base_thresholds, "buy": float(buy)}
            wt = {k: float(v) * scale for k, v in base_weights.items()}
            cfg = _bt_config(wt, th, risk, backtest_cfg, guards)
            result = run_backtest(prepared, cfg, max_hold=MAXHOLD)
            equity = pd.Series(result.get("equity_curve", []), dtype=float)
            returns = equity.pct_change().replace([float("inf"), float("-inf")], pd.NA).dropna()
            trials.append(returns.to_numpy(dtype=float))
    return tuple(trials)


def summarize(rows: tuple[dict[str, Any], ...], key: str) -> dict[str, Any]:
    """Duyarlılık ızgarasının kararlılık özeti."""
    if not rows:
        return {"positive_pct": 0.0, "best": None, "worst": None}
    values = [float(r.get(key, 0) or 0) for r in rows]
    positive = sum(1 for v in values if v > 0)
    best = max(rows, key=lambda r: float(r.get(key, 0) or 0))
    worst = min(rows, key=lambda r: float(r.get(key, 0) or 0))
    return {
        "positive_pct": round(positive / len(rows) * 100, 1),
        "best": best,
        "worst": worst,
        "stable": positive / len(rows) >= 0.5,
    }


# ------------------------------------------------------------------ MİKRO R/R DOĞRULAMA
# Araştırma (Frontiers 2026, Mykola-Quant 2026): mikro sinyaller %0.30 komisyon
# sonrası ayakta kalmıyor. Bu bölüm sadece ÖLÇER — emir/limit/state değiştirmez.
MICRO_FEE_PCT = 0.25
MICRO_SLIP_PCT = 0.05
MICRO_TP_PCT = 1.50
MICRO_STOP_PCT = 1.00


def _micro_sim(bars: list[dict[str, float]], stop_pct: float) -> dict[str, Any]:
    pos = None
    trades = wins = 0
    net = 0.0
    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    for b in bars:
        o, h, low = b["o"], b["h"], b["l"]
        if pos is None:
            if b.get("entry"):
                pos = o * (1 + MICRO_SLIP_PCT / 100)
            continue
        e = pos
        if low <= e * (1 - stop_pct / 100):
            px = e * (1 - stop_pct / 100) * (1 - MICRO_SLIP_PCT / 100)
            r = (px - e) / e * 100 - MICRO_FEE_PCT
        elif h >= e * (1 + MICRO_TP_PCT / 100):
            px = e * (1 + MICRO_TP_PCT / 100) * (1 - MICRO_SLIP_PCT / 100)
            r = (px - e) / e * 100 - MICRO_FEE_PCT
        else:
            peak = max(peak, equity)
            max_dd = min(max_dd, equity / peak - 1)
            continue
        net += r
        equity *= (1 + r / 100)
        trades += 1
        wins += 1 if r > 0 else 0
        pos = None
        peak = max(peak, equity)
        max_dd = min(max_dd, equity / peak - 1)
    return {"trades": trades, "wins": wins,
            "win_rate": round(wins / trades * 100, 1) if trades else 0.0,
            "net_pct": round(net, 3), "max_dd_pct": round(max_dd * 100, 2),
            "final_equity": round(equity, 4)}


def micro_walk_forward(bars: list[dict[str, float]],
                       stop_pct: float = MICRO_STOP_PCT,
                       train_frac: float = 0.7) -> dict[str, Any]:
    n = len(bars)
    if n < 200:
        return {"ok": False, "reason": f"yetersiz veri: {n} bar"}
    cut = int(n * train_frac)
    a = _micro_sim(bars[:cut], stop_pct)
    b = _micro_sim(bars[cut:], stop_pct)
    test = bars[cut:]
    bh = ((test[-1]["c"] / test[0]["c"] - 1) * 100) if test and test[0]["c"] > 0 else 0.0
    credible = b["trades"] >= 100 and b["net_pct"] > 0 and a["net_pct"] > 0
    return {"ok": True, "train": a, "test": b, "buy_hold_test_pct": round(bh, 2),
            "credible": credible,
            "verdict": ("GÜVENİLİR" if credible else
                        "KANIT YOK — OOS negatif / <100 işlem / bozulma"),
            "fee_pct": MICRO_FEE_PCT, "slippage_pct": MICRO_SLIP_PCT,
            "stop_pct": stop_pct,
            "at": time.strftime("%Y-%m-%d %H:%M:%S")}


def micro_report(results: dict[str, Any]) -> None:
    import json as _json

    from ui import auth as _auth

    p = _auth.USERS_DIR / "validation_report.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
