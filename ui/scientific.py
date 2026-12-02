"""
Bilimsel strateji doğrulama araçları.

Kaynak: Bailey & López de Prado (DSR, PBO/CSCV), López de Prado (purge/embargo),
Brier (kalibrasyon). Amaç: "güzel backtest"i değil, **gerçek edge** olup olmadığını ölçmek.
"""

from __future__ import annotations

import math
import statistics
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from borsa_bot.backtest import run_backtest


_NORM = statistics.NormalDist()


def _sharpe(returns: np.ndarray) -> float:
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 3:
        return 0.0
    std = float(np.std(r, ddof=1))
    return float(np.mean(r) / std) if std > 0 else 0.0


def _moments(r: np.ndarray) -> tuple[float, float]:
    r = np.asarray(r, dtype=float)
    if len(r) < 3:
        return 0.0, 3.0
    mean = float(np.mean(r))
    sd = float(np.std(r, ddof=1))
    if sd == 0:
        return 0.0, 3.0
    z = (r - mean) / sd
    return float(np.mean(z ** 3)), float(np.mean(z ** 4))


def deflated_sharpe(trial_returns: list[np.ndarray], n_trials: int | None = None) -> dict[str, Any]:
    """Bailey-López de Prado Deflated Sharpe Ratio (çoklu test düzeltmesi)."""
    if len(trial_returns) < 2:
        return {"available": False, "reason": "DSR için en az 2 deneme gerekir."}
    _pairs = [(i, _sharpe(r)) for i, r in enumerate(trial_returns)]
    _pairs = [(i, s) for i, s in _pairs if math.isfinite(s)]
    n = int(n_trials or len(_pairs))
    if n <= 1 or len(_pairs) < 2:
        return {"available": False, "reason": "Geçerli deneme sayısı yok."}
    _ids = np.array([i for i, _ in _pairs], dtype=int)
    sharpes = np.array([s for _, s in _pairs], dtype=float)

    # Aykırı Sharpe'lar (çok kısa/sabit seriler) σ_SR'i patlatıyordu:
    # gerçek veride hurdle 1e15 çıkıp DSR her zaman 0'a düşüyordu.
    # %2-%98 winsorize + makul üst sınır ile formül anlamlı kalır.
    lo, hi = np.percentile(sharpes, [2, 98])
    wins = np.clip(sharpes, lo, hi)
    sigma_sr = float(np.std(wins, ddof=1))
    sigma_sr = min(sigma_sr, 3.0)  # periyodik Sharpe için makul üst sınır

    gamma = 0.5772156649015329
    try:
        extreme = (
            (1 - gamma) * _NORM.inv_cdf(1 - 1 / n)
            + gamma * _NORM.inv_cdf(1 - 1 / (n * math.e))
        )
    except (ValueError, ZeroDivisionError):
        extreme = 0.0
    hurdle = sigma_sr * extreme

    _best_pos = int(np.argmax(sharpes))
    champion = trial_returns[int(_ids[_best_pos])]
    sr = float(sharpes[_best_pos])
    g3, g4 = _moments(champion)
    denom = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr * sr))
    z = (sr - hurdle) * math.sqrt(max(len(champion) - 1, 1)) / denom
    dsr = float(_NORM.cdf(z))
    return {
        "available": True,
        "observed_sr": round(sr, 4),
        "hurdle_sr": round(hurdle, 4),
        "n_trials": n,
        "dsr": round(dsr, 3),
        "verdict": (
            "Şansla uyumlu; strateji kanıtlanmadı."
            if dsr < 0.95 else "Çoklu test düzeltmesinden sonra anlamlı."
        ),
    }


def _align_trials(trial_returns: list[Any]) -> tuple[np.ndarray, list[Any], str]:
    """Deneme serilerini ZAMAN ETİKETİNE göre hizalar (kör kırpma YOK).

    - pd.Series (DatetimeIndex) gelirse dış birleşim (outer join) yapılır;
      eksik tarihler NaN olarak bırakılır ve Sharpe hesabında atlanır.
    - Dizi gelirse pozisyon indeksi kullanılır; farklı uzunluklar yine NaN ile
      hizalanır, en kısa seriye kırpılmaz.
    """
    series: list[pd.Series] = []
    for i, r in enumerate(trial_returns):
        if isinstance(r, pd.Series):
            s = r.astype(float).copy()
            if not isinstance(s.index, pd.DatetimeIndex):
                s.index = pd.RangeIndex(len(s))
        else:
            arr = np.asarray(r, dtype=float)
            s = pd.Series(arr, index=pd.RangeIndex(len(arr)))
        s = s[~s.index.duplicated(keep="last")].sort_index()
        s.name = i
        series.append(s)
    if not series:
        return np.empty((0, 0), dtype=float), [], "none"
    kind = "timestamp" if all(isinstance(s.index, pd.DatetimeIndex) for s in series) else "position"
    aligned = pd.concat(series, axis=1)  # outer join, NaN korunur
    return aligned.to_numpy(dtype=float), list(aligned.index), kind


def pbo_cscv(trial_returns: list[Any], slices: int = 8) -> dict[str, Any]:
    """CSCV ile aşırı uyum olasılığı — seriler tarihe göre hizalanır."""
    if len(trial_returns) < 5:
        return {"available": False, "reason": "PBO için en az 5 deneme gerekir."}
    matrix, index, kind = _align_trials(trial_returns)
    T, N = matrix.shape
    S = int(min(slices, max(4, T // 20)))
    if S % 2 or S < 4:
        S -= 1
    # 4 dilimlik kaba CSCV için 12 gözlem yeterli (dilim başına 3 bar).
    # 8 dilim istenirse 20+ bar şart. Eski sabit T<20 kontrolü küçük veride
    # PBO'yu hiç ölçülemez bırakıyordu.
    if N < 5 or T < max(12, S * 2):
        return {"available": False,
                "reason": f"PBO için ≥{max(12, S*2)} gözlem ve ≥5 seri gerekli; T={T}, N={N}"}
    chunks = np.array_split(np.arange(T), S)

    logits: list[float] = []
    oos_ranks: list[float] = []
    for selected in combinations(range(S), S // 2):
        is_idx = np.concatenate([chunks[i] for i in selected])
        oos_idx = np.concatenate([chunks[i] for i in range(S) if i not in selected])
        # NaN'ler _sharpe içinde zaten atlanır; sıfırla DOLDURULMAZ (sızıntı olmasın).
        is_sh = np.array([_sharpe(matrix[is_idx, j]) for j in range(N)])
        oos_sh = np.array([_sharpe(matrix[oos_idx, j]) for j in range(N)])
        champion = int(np.argmax(is_sh))
        rank = float(np.mean(oos_sh <= oos_sh[champion]))
        oos_ranks.append(rank)
        omega = min(max(rank, 1e-6), 1 - 1e-6)
        logits.append(math.log(omega / (1 - omega)))

    if not logits:
        return {"available": False, "reason": "CSCV kombinasyonu üretilemedi."}
    pbo = float(np.mean(np.array(logits) < 0))
    median_rank = float(np.median(oos_ranks))
    return {
        "available": True,
        "pbo": round(pbo, 3),
        "combinations": len(logits),
        "slices": S,
        "trials": N,
        "aligned_by": kind,
        "aligned_points": T,
        "median_oos_rank": round(median_rank, 3),
        "verdict": (
            "Düşük aşırı uyum riski (PBO < 0.10)."
            if pbo < 0.10
            else "Orta risk." if pbo < 0.50
            else "Yüksek aşırı uyum riski; seçim şansla tutarlı."
        ),
    }


def _stationary_bootstrap(
    r: np.ndarray, rng: np.random.Generator, block_size: int
) -> np.ndarray:
    """Politis-Romano stationary bootstrap: geometrik blok uzunluğu, döngüsel sarma."""
    n = len(r)
    out: list[float] = []
    while len(out) < n:
        start = int(rng.integers(0, n))
        length = int(rng.geometric(1.0 / block_size))
        for j in range(length):
            out.append(float(r[(start + j) % n]))
            if len(out) == n:
                break
    return np.asarray(out, dtype=float)


def _moving_block_bootstrap(
    r: np.ndarray, rng: np.random.Generator, block_size: int
) -> np.ndarray:
    """Sabit uzunluklu hareketli blok bootstrap (otokorelasyonu korur)."""
    n = len(r)
    out: list[float] = []
    while len(out) < n:
        start = int(rng.integers(0, n))
        out.extend(float(r[(start + j) % n]) for j in range(block_size))
    return np.asarray(out[:n], dtype=float)


def permutation_test(
    returns: np.ndarray,
    iterations: int = 1000,
    seed: int = 42,
    method: str = "iid",
    block_size: int | None = None,
) -> dict[str, Any]:
    """Getiriler için şans dağılımı. Otokorelasyonlu serilerde block/stationary bootstrap.

    - ``method='iid'``  : klasik permütasyon (getiriler bağımsız varsayılır).
    - ``method='block'``: hareketli blok bootstrap.
    - ``method='stationary'``: geometrik bloklu stationary bootstrap.

    Varsayılan 'iid' geriye dönük uyumluluk içindir; finansal seriler için
    'stationary' tercih edilmelidir (volatilite kümelenmesini korur).
    """
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 10:
        return {"available": False, "reason": "Permütasyon için yetersiz veri."}
    method = str(method).strip().lower()
    if method not in ("iid", "block", "stationary"):
        return {"available": False, "reason": f"Bilinmeyen null modeli: {method}"}
    if method != "iid":
        block_size = max(int(block_size or 1), 1)
    observed = _sharpe(r)
    rng = np.random.default_rng(seed)
    # H0: μ = 0. Null dağılımı GÖZLENEN ortalamanın etrafında merkezlenirse
    # bootstrap/permütasyon p-değeri ~0,5'e yapışır ve hiçbir edge'i test edemez.
    # Bu yüzden tüm yöntemlerde MERKEZLENMİŞ seriyi kullanıyoruz.
    r0 = r - float(np.mean(r))

    def _null_sample() -> np.ndarray:
        if method == "iid":
            # İşaret değiştirme + merkezleme: varyans korunur, ortalama 0'a zıplar.
            return rng.choice(np.array([-1.0, 1.0]), size=len(r0)) * r0
        if method == "block":
            return _moving_block_bootstrap(r0, rng, block_size or 1)
        return _stationary_bootstrap(r0, rng, block_size or 1)

    null = np.array([_sharpe(_null_sample()) for _ in range(iterations)])
    # +1 düzeltmesi — p=0 asla raporlanmaz (monte-carlo standart hatası).
    p_value = float((1 + int(np.sum(null >= observed))) / (iterations + 1))
    result = {
        "available": True,
        "method": method,
        "block_size": int(block_size) if method != "iid" else None,
        "observed_sr": round(observed, 4),
        "null_mean_sr": round(float(null.mean()), 4),
        "null_std_sr": round(float(np.std(null)), 4),
        "p_value": round(p_value, 4),
    }
    note = "" if method == "iid" else f" ({method} bootstrap, blok={block_size})"
    result["verdict"] = ("Şansla açıklanamaz (p<0.05)" + note + "."
                         if p_value < 0.05 else "Şansla uyumlu; kanıt yok" + note + ".")
    return result


def purged_walk_forward(
    df: pd.DataFrame,
    indicators: Any,
    weights: Any,
    thresholds: Any,
    risk: Any,
    backtest_cfg: Any,
    guards: Any,
    windows: int = 4,
    purge_bars: int = 90,
    embargo_bars: int = 5,
    maxhold: int = 90,
) -> tuple[dict[str, Any], ...]:
    """Çakışmasız fold'lar + purge + embargo'lu walk-forward.

    * ``purge_bars`` strateji ``maxhold`` değerinin ALTINA inemez (varsayılan 90).
      Aksi halde eğitim etiketi test dönemine taşar (look-ahead).
    * Yetersiz veride TEK fold'a sessizce düşülmez; açık bir uyarı satırı döner.
    * Göstergeler tüm veride tek sefer hesaplanıp dilimlenmez; her fold için
      yalnızca o fold'un test sonuna kadar olan veriden yeniden üretilir.
    """
    from ui.validation import MAXHOLD, WARMUP, _prepare, purged_folds

    maxhold = max(int(maxhold), 1)
    purge_bars = max(int(purge_bars), maxhold, MAXHOLD)
    n = len(df)
    folds = purged_folds(n, windows, purge_bars, embargo_bars)
    cfg = {
        "signal_weights": dict(weights), "signal_thresholds": dict(thresholds),
        "risk": dict(risk), "backtest": dict(backtest_cfg), "guards": dict(guards or {}),
    }
    if len(folds) < 2:
        return ({
            "Pencere": 0,
            "Eğitim sonu": "—",
            "Test aralığı": "—",
            "Purge": purge_bars, "Embargo": embargo_bars, "Maxhold": maxhold,
            "Eğitim getiri %": 0.0, "Test getiri %": 0.0,
            "Test işlem": 0, "Test kazanma %": 0.0, "Test max düşüş %": 0.0,
            "Yeterli veri": False,
            "Uyarı": (f"En az 2 bağımsız purge'lu fold için {n} bar yetersiz "
                      f"(purge≥{purge_bars}, maxhold={maxhold}). Sonuç üretilmedi; "
                      "tek fold sessizce kabul edilmedi."),
        },)

    rows: list[dict[str, Any]] = []
    for k, (tr_s, tr_e, te_s, te_e) in enumerate(folds):
        # Gösterge durumu fold'a özgü; test, purge/embargo sonrası başlar.
        train = _prepare(df.iloc[:tr_e], dict(indicators)).iloc[tr_s:tr_e]
        test = _prepare(df.iloc[:te_e], dict(indicators)).iloc[
            max(tr_s, te_s - WARMUP):te_e
        ]
        # Isınma barlarındaki işlemleri OOS metriklerine karıştırmayız.
        from ui.validation import _net_metrics

        in_sample = run_backtest(train, cfg, max_hold=maxhold)
        out_sample = run_backtest(test, cfg, max_hold=maxhold)
        tr = _net_metrics(in_sample, df.index[tr_s])
        te = _net_metrics(out_sample, df.index[te_s])
        rows.append({
            "Pencere": k + 1,
            "Eğitim sonu": str(df.index[tr_e - 1])[:10],
            "Test aralığı": f"{str(df.index[te_s])[:10]} → {str(df.index[te_e - 1])[:10]}",
            "Purge": purge_bars, "Embargo": embargo_bars, "Maxhold": maxhold,
            "Eğitim getiri %": tr["total_return_pct"],
            "Test getiri %": te["total_return_pct"],
            "Test işlem": te["trades"],
            "Test kazanma %": te["net_win_pct"],
            "Test net beklenti %": te["net_expectancy_pct"],
            "Test max düşüş %": te["max_drawdown_pct"],
            "Yeterli veri": True,
        })
    return tuple(rows)


def _wilson_interval(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score güven aralığı (küçük örneklemlerde Normal'den daha dürüst)."""
    if n <= 0:
        return 0.0, 1.0
    p = wins / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


CALIBRATION_MIN_SAMPLES = 30


def calibration_report(outcomes: list[dict[str, Any]]) -> dict[str, Any]:
    """Brier, Brier skill, Wilson aralıkları ve güvenilirlik diyagramı verisi.

    Önceden 5 işlem yeterli sayılıyordu; bu, gürültüden 'kalibre' sonucu
    çıkarıyordu. Artık en az 30 gerçekleşmiş işlem şart.
    """
    rows = [o for o in outcomes if o.get("confidence") and "pnl_pct" in o]
    if len(rows) < CALIBRATION_MIN_SAMPLES:
        return {
            "available": False,
            "min_samples": CALIBRATION_MIN_SAMPLES,
            "reason": (f"Kalibrasyon için en az {CALIBRATION_MIN_SAMPLES} gerçekleşmiş "
                       f"işlem gerekir (elimizde {len(rows)})."),
        }
    probs = np.array([float(o["confidence"]) / 100 for o in rows])
    actual = np.array([1.0 if float(o["pnl_pct"]) > 0 else 0.0 for o in rows])
    brier = float(np.mean((probs - actual) ** 2))
    base = float(actual.mean())
    bss = 1 - brier / (base * (1 - base)) if 0 < base < 1 else 0.0
    lo, hi = _wilson_interval(int(actual.sum()), len(rows))

    buckets: list[dict[str, Any]] = []
    reliability: list[dict[str, Any]] = []
    ece = 0.0
    for low, high in ((0, 40), (40, 60), (60, 80), (80, 101)):
        subset = [o for o in rows if low <= float(o["confidence"]) < high]
        if not subset:
            continue
        pred = float(np.mean([float(o["confidence"]) for o in subset]))
        wins = sum(1 for o in subset if float(o["pnl_pct"]) > 0)
        act = wins / len(subset)
        blo, bhi = _wilson_interval(wins, len(subset))
        gap = act * 100 - pred
        buckets.append({
            "Güven aralığı": f"{low}-{min(high,100)}",
            "Örnek": len(subset),
            "Ort. tahmin %": round(pred, 1),
            "Gerçek kazanma %": round(act * 100, 1),
            "Sapma": round(gap, 1),
            "Wilson %": f"[{blo*100:.1f}, {bhi*100:.1f}]",
        })
        reliability.append({
            "bin": f"{low}-{min(high,100)}",
            "mean_predicted": round(pred / 100, 4),
            "observed": round(act, 4),
            "n": len(subset),
            "ci_low": round(blo, 4),
            "ci_high": round(bhi, 4),
        })
        ece += len(subset) / len(rows) * abs(act - pred / 100)

    return {
        "available": True,
        "samples": len(rows),
        "min_samples": CALIBRATION_MIN_SAMPLES,
        "brier": round(brier, 4),
        "brier_skill": round(bss, 3),
        "actual_rate": round(base, 4),
        "wilson_ci": [round(lo, 4), round(hi, 4)],
        "buckets": buckets,
        "reliability": reliability,
        "ece": round(ece, 4),
        "verdict": (
            "Güven tahminleri iyi kalibre (ECE ≤ 0.05)."
            if ece <= 0.05
            else "Güven tahminleri gerçek sonuçlardan sapıyor; dikkatli yorumlayın."
        ),
        # BSS ayrı bir BECERİ metriğidir; kalibrasyon kararına karıştırılmaz.
        "skill_flag": bool(bss > 0),
    }


def data_quality(df: pd.DataFrame) -> dict[str, Any]:
    """OHLCV veri bütünlüğü — OHLC invariantları, hacim, NaN, tekrar, boşluk, stale.

    Kontroller:
    * High >= max(Open, Close), Low <= min(Open, Close), High >= Low
    * Tüm fiyatlar > 0, Volume > 0
    * NaN / Infinity, tekrar eden tarih, kronoloji bozulması
    * Zaman serisi boşlukları (medyan adımın 3 katından büyük)
    * Stale (ardışık aynı OHLCV) tekrarları
    * Uç günlük getiri (>%25)
    """
    issues: list[str] = []
    counts: dict[str, int] = {
        "nan_rows": 0, "nonpositive_price": 0, "high_violations": 0,
        "low_violations": 0, "zero_volume": 0, "duplicate_index": 0,
        "time_gaps": 0, "stale_runs": 0, "extreme_returns": 0,
    }
    if df is None or df.empty:
        return {"ok": False, "issues": ["Veri boş."], "counts": counts, "rows": 0}
    if df.index.has_duplicates:
        counts["duplicate_index"] = int(df.index.duplicated().sum())
        issues.append(f"{counts['duplicate_index']} tekrar eden tarih satırı var.")

    needed = ["Open", "High", "Low", "Close", "Volume"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        issues.append(f"Eksik kolonlar: {missing}")
        return {"ok": False, "issues": issues, "counts": counts, "rows": len(df)}

    ohlc = df[needed].apply(pd.to_numeric, errors="coerce")
    finite = np.isfinite(ohlc.to_numpy(dtype=float)).all(axis=1)
    counts["nan_rows"] = int((~finite).sum())
    if counts["nan_rows"]:
        issues.append(f"{counts['nan_rows']} satırda NaN/Infinity OHLCV var.")

    prices = ohlc[["Open", "High", "Low", "Close"]]
    nonpos = (prices <= 0).any(axis=1) & finite
    counts["nonpositive_price"] = int(nonpos.sum())
    if counts["nonpositive_price"]:
        issues.append(f"{counts['nonpositive_price']} satırda sıfır/negatif fiyat var.")

    hi_bad = (ohlc["High"] < ohlc[["Open", "Close"]].max(axis=1)) & finite
    lo_bad = (ohlc["Low"] > ohlc[["Open", "Close"]].min(axis=1)) & finite
    hi_bad |= (ohlc["High"] < ohlc["Low"]) & finite
    counts["high_violations"] = int(hi_bad.sum())
    counts["low_violations"] = int(lo_bad.sum())
    if counts["high_violations"]:
        issues.append(f"{counts['high_violations']} satırda High < max(Open, Close) (OHLC ihlali).")
    if counts["low_violations"]:
        issues.append(f"{counts['low_violations']} satırda Low > min(Open, Close) (OHLC ihlali).")

    vol_bad = (ohlc["Volume"] <= 0) & finite
    counts["zero_volume"] = int(vol_bad.sum())
    if counts["zero_volume"]:
        issues.append(f"{counts['zero_volume']} satırda sıfır/negatif hacim var.")

    # Zaman boşlukları / kronoloji
    idx = df.index
    if isinstance(idx, pd.DatetimeIndex):
        deltas = idx.to_series().diff().dropna()
        if len(deltas) >= 3:
            median = deltas.median()
            if median.total_seconds() > 0:
                counts["time_gaps"] = int((deltas > median * 3).sum())
    else:
        steps = pd.Series(np.asarray(idx, dtype=float)).diff().dropna() if len(idx) else pd.Series(dtype=float)
        if len(steps) >= 3 and steps.median() > 0:
            counts["time_gaps"] = int((steps > steps.median() * 3).sum())
    if counts["time_gaps"]:
        issues.append(f"{counts['time_gaps']} anomal zaman boşluğu (gap) var.")

    # Stale: ardışık birebir aynı OHLCV satırları
    stale = (ohlc[needed].shift(1) == ohlc[needed]).all(axis=1)
    counts["stale_runs"] = int(stale.sum())
    if counts["stale_runs"]:
        issues.append(f"{counts['stale_runs']} ardışık aynı OHLCV satırı (stale veri) var.")

    rets = ohlc["Close"].pct_change().replace([float("inf"), float("-inf")], np.nan).dropna()
    counts["extreme_returns"] = int((rets.abs() > 0.25).sum())
    if counts["extreme_returns"]:
        issues.append(f"{counts['extreme_returns']} adet %25 üzeri günlük hareket (split/veri hatası olabilir).")

    return {"ok": not issues, "rows": len(df), "issues": issues, "counts": counts}
