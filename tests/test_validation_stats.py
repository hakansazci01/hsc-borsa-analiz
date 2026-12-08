"""İstatistik motorunun DÜRÜSTLÜK testleri — tamamen offline, sentetik veri.

Doğrulanan kusurlar: look-ahead gate, çakışan fold'lar, purge < maxhold,
gross kazanma oranı, kör kırpma (PBO), iid null, 5 işlemlik kalibrasyon,
eksik OHLC invariantları, deneme defteri sayısı ve EDGE fail-closed davranışı.
"""

from __future__ import annotations

import itertools
import json
import math

import numpy as np
import pandas as pd
import pytest


def _ohlcv(n: int = 1200, seed: int = 7, spike_from: int | None = None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    wave = np.sin(np.arange(n) / 11.0)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.006, n) + wave * 0.002))
    if spike_from is not None:
        close[spike_from:] *= 20.0  # yalnızca GELECEK (son) barları değiştirir
    high = close * 1.004
    low = close * 0.996
    open_ = np.concatenate(([close[0]], close[:-1]))
    return pd.DataFrame(
        {
            "Open": open_, "High": high, "Low": low,
            "Close": close, "Volume": np.full(n, 1_000_000.0),
        },
        index=pd.date_range("2020-01-01", periods=n, freq="D"),
    )


# ---------------------------------------------------------------- fold geometrisi

def test_purged_folds_nonoverlapping_and_purge_ge_maxhold() -> None:
    from ui.validation import MAXHOLD, purged_folds

    folds = purged_folds(1200, 4, purge_bars=20, embargo_bars=5)  # 20 < 90 gelmesine rağmen
    assert len(folds) == 4
    for (tr_s, tr_e, te_s, te_e) in folds:
        assert 0 <= tr_s < tr_e < te_s < te_e <= 1200
        assert te_s - tr_e >= MAXHOLD + 5  # purge >= maxhold + embargo
    for a, b in itertools.pairwise(folds):
        assert b[0] >= a[3], "fold'lar çakışıyor: sonraki eğitim önceki testin içinde"
    # Aynı fonksiyon purge'u yukarı yuvarlamalı
    assert purged_folds(1200, 4, purge_bars=1)[0][2] - purged_folds(1200, 4, purge_bars=1)[0][1] >= MAXHOLD


def test_too_little_data_does_not_silently_become_one_fold() -> None:
    from ui.scientific import purged_walk_forward
    from ui.validation import purged_folds

    assert purged_folds(90, 4) == []  # 90 bar, purge 90 → sıfır geçerli fold
    rows = purged_walk_forward(
        _ohlcv(90, seed=3), {}, {}, {}, {}, {}, {}, windows=4,
        purge_bars=20, embargo_bars=5,
    )
    assert len(rows) == 1 and rows[0]["Pencere"] == 0
    assert rows[0]["Yeterli veri"] is False and "tek fold" in rows[0]["Uyarı"]
    assert rows[0]["Purge"] >= 90


# ---------------------------------------------------------------- look-ahead / net

def test_crypto_gate_uses_training_data_only() -> None:
    from ui.validation import crypto_walk_forward

    base = _ohlcv(1200, seed=11)
    future = base.copy()
    future.iloc[-1, future.columns.get_loc("Close")] *= 50.0  # son kapanışı uçur
    a = crypto_walk_forward(base, windows=4)
    b = crypto_walk_forward(future, windows=4)
    assert len(a) == len(b) == 4
    for ra, rb in zip(a, b):
        # Son bar hiçbir fold'un eğitiminde olmadığı için gate METNİ değişmemeli.
        assert ra["20-CHECK GATE"] == rb["20-CHECK GATE"]
        assert "eğitim sonu" in ra["20-CHECK GATE"].lower()
        assert "20-CHECK GATE" in ra
        assert "16-CHECK GATE" not in ra
        assert ra["Purge"] >= 90 and ra["Maxhold"] >= 90


def test_reason_is_derived_and_net_metrics_are_used(monkeypatch: pytest.MonkeyPatch) -> None:
    import ui.validation as v
    from ui.validation import crypto_walk_forward

    df = _ohlcv(1200, seed=5)
    # _prepare yerine kimlik: göstergelere ihtiyaç yok, net metrik odaklı.
    monkeypatch.setattr(v, "_prepare", lambda frame, indicators: frame)

    # Her fold'un test başlangıcından SONRA bir tarih (filtreye takılmasın).
    last_day = str(df.index[-1])[:10]

    def fake_bt(frame, cfg, **kwargs):  # max_hold vb. opsiyonel override'ları kabul et
        return {
            "trades": [
                {"type": "EXIT", "date": last_day, "pnl_pct": 50.0,
                 "net_pnl_pct": -5.0, "net_pnl": -1.0},
                {"type": "EXIT", "date": last_day, "pnl_pct": 50.0,
                 "net_pnl_pct": -3.0, "net_pnl": -0.5},
            ],
            "total_return_pct": -1.0, "max_drawdown_pct": -2.0,
            "win_rate_pct": 100.0,     # GROSS — asla kullanılmamalı
            "net_win_rate_pct": 0.0,   # NET — kullanılmalı
        }

    monkeypatch.setattr(v, "run_backtest", fake_bt)
    rows = v._walk_forward_rows(df, {}, {}, {}, {}, {}, {}, windows=4)
    assert len(rows) == 4
    for r in rows:
        assert r["Test kazanma %"] == 0.0, "gross win_rate_pct sızıntısı"
        assert r["Test net beklenti %"] == pytest.approx(-4.0)
        assert r["Test işlem"] == 2

    # 'Neden' sabit anlatı değil, ölçülen rakamlardan üretilmeli.
    cr = crypto_walk_forward(_ohlcv(1200, seed=9), windows=4)
    for r in cr:
        assert r["Neden"].strip()
        assert ("işlem" in r["Neden"] and "%" in r["Neden"])
        assert "ayı rejiminde" not in r["Neden"]  # eski hardcoded anlatı


# ---------------------------------------------------------------- PBO / bootstrap

def test_pbo_aligns_by_timestamp_without_truncation() -> None:
    from ui.scientific import pbo_cscv

    rng = np.random.default_rng(2)
    idx1 = pd.date_range("2020-01-01", periods=100, freq="D")
    idx2 = pd.date_range("2020-01-15", periods=90, freq="D")
    series = [pd.Series(rng.normal(0.0005, 0.01, len(i)), index=i)
              for i in (idx1, idx2, idx1, idx2, idx1, idx2)]
    res = pbo_cscv(series, slices=6)
    assert res["available"] is True
    assert res["aligned_by"] == "timestamp"
    assert res["aligned_points"] > 100, "en kısa seriye kör kırpma yapıldı"


def test_permutation_stationary_bootstrap_option() -> None:
    from ui.scientific import permutation_test

    r = np.random.default_rng(4).normal(0.001, 0.01, 200)
    iid = permutation_test(r, iterations=200, seed=1, method="iid")
    stat = permutation_test(r, iterations=200, seed=1, method="stationary", block_size=20)
    assert iid["method"] == "iid" and iid["block_size"] is None
    assert stat["method"] == "stationary" and stat["block_size"] == 20
    assert 0.0 <= stat["p_value"] <= 1.0
    assert stat["verdict"] != iid["verdict"] or stat["null_mean_sr"] != iid["null_mean_sr"]


# ---------------------------------------------------------------- kalibrasyon / veri

def test_calibration_requires_30_and_reports_wilson() -> None:
    from ui.scientific import CALIBRATION_MIN_SAMPLES, calibration_report

    few = [{"confidence": 70, "pnl_pct": 1 if i % 2 else -1} for i in range(29)]
    r = calibration_report(few)
    assert r["available"] is False and str(CALIBRATION_MIN_SAMPLES) in r["reason"]

    many = [{"confidence": 70, "pnl_pct": 1 if i % 3 else -1} for i in range(45)]
    r = calibration_report(many)
    assert r["available"] is True and r["samples"] == 45
    assert r["buckets"] and "Wilson %" in r["buckets"][0]
    assert r["reliability"] and 0 <= r["ece"] <= 1
    assert len(r["wilson_ci"]) == 2 and r["wilson_ci"][0] <= r["wilson_ci"][1]


def test_data_quality_ohlc_invariants() -> None:
    from ui.scientific import data_quality

    df = _ohlcv(120, seed=8)
    df.iloc[5, df.columns.get_loc("High")] = float(df["Open"].iloc[5]) - 5  # High < Open
    df.iloc[6, df.columns.get_loc("Low")] = float(df["Close"].iloc[6]) + 5   # Low > Close
    df.iloc[7, df.columns.get_loc("Volume")] = 0.0
    df.iloc[8, df.columns.get_loc("Close")] = -1.0
    df = pd.concat([df, df.iloc[[10]]])  # tekrar tarih
    df.iloc[30, df.columns.get_loc("Open"):df.columns.get_loc("Volume") + 1] = \
        df.iloc[29, df.columns.get_loc("Open"):df.columns.get_loc("Volume") + 1].values  # stale

    dq = data_quality(df)
    assert dq["ok"] is False
    blob = " ".join(dq["issues"])
    assert "High" in blob and "Low" in blob
    assert "hacim" in blob and "negatif fiyat" in blob
    assert "stale" in blob and "tarih" in blob
    assert dq["counts"]["high_violations"] >= 1
    assert dq["counts"]["low_violations"] >= 1
    assert dq["counts"]["zero_volume"] >= 1
    assert dq["counts"]["stale_runs"] >= 1


# ---------------------------------------------------------------- defter / DSR

def test_ledger_records_every_variant_and_counts_all(tmp_path) -> None:
    from ui.trial_ledger import (
        all_trials,
        effective_n_trials,
        summary,
    )
    from ui.trial_ledger import (
        record as rec,
    )

    p = tmp_path / "ledger.jsonl"
    for i in range(6):
        rec("grid", params={"buy": i % 2, "variant": i},
            metrics={"net_expectancy": i / 10.0, "trades": 30},
            status=("failed" if i == 0 else "discarded" if i == 1 else "completed"),
            code_version="test", path=p)
    trials = all_trials(p)
    assert len(trials) == 6
    s = summary(p)
    assert s["total_trials"] == 6
    assert s["by_status"] == {"failed": 1, "discarded": 1, "completed": 4}
    assert s["code_versions"] == ["test"]
    assert 1 <= s["effective_trials"] <= 6

    # Birbirinin kopyası 5 deneme → etkin sayı 1 (korelasyon rankı).
    dup = tmp_path / "dup.jsonl"
    for i in range(5):
        rec("grid", params={"buy": 1.0}, metrics={"net_expectancy": 0.1, "trades": 30},
            code_version="test", path=dup)
    assert effective_n_trials(path=dup) == 1


def test_dsr_penalized_by_full_registry_count() -> None:
    from ui.scientific import deflated_sharpe

    r = np.random.default_rng(12).normal(0.0012, 0.01, 240)
    trials = [r, r * 0.8, -r * 0.3]
    small = deflated_sharpe(trials, n_trials=15)
    full = deflated_sharpe(trials, n_trials=150)
    assert small["available"] and full["available"]
    assert full["hurdle_sr"] > small["hurdle_sr"]
    assert full["dsr"] <= small["dsr"]
    assert full["n_trials"] == 150


# ---------------------------------------------------------------- EDGE KAPISI

def test_edge_verdict_atomic_write_and_fail_closed(tmp_path, monkeypatch) -> None:
    import ui.order_gate as og
    from ui.trial_ledger import compute_verdict, read_edge_verdict, write_edge_verdict

    path = tmp_path / "edge_verdict.json"
    monkeypatch.setattr(og, "EDGE_FILE", path)

    good = {"dsr": 0.97, "pbo": 0.05, "oos_expectancy": 0.35,
            "trades": 45, "max_drawdown_pct": 12.0}
    # KESİN SİSTEM TANIMI Kapı 1: backtest iyi olsa bile PAPER kanıtı yoksa NO-GO.
    v = write_edge_verdict(good)
    assert v["go"] is False
    assert any("paper" in str(x) for x in v["failed_criteria"])

    from ui import paper_forward as pf

    monkeypatch.setattr(pf, "edge_ready", lambda *a, **k: {
        "go": True, "reason_codes": [], "reasons": [],
        "stats": {"completed_trades": 30, "net_total": 1.0}})
    from ui import weekly_audit

    monkeypatch.setattr(weekly_audit, "go_gate", lambda: (True, "test"))
    monkeypatch.setattr(weekly_audit, "status", lambda: True)
    v = write_edge_verdict(good)
    assert v["go"] is True and read_edge_verdict()["go"] is True
    assert og.edge_status()["go"] is True
    assert {"dsr", "pbo", "oos_expectancy", "trades", "max_drawdown_pct"} <= set(v)

    bad = {**good, "pbo": 0.20, "trades": 10, "max_drawdown_pct": 25.0}
    v = write_edge_verdict(bad)
    assert v["go"] is False and len(v["failed_criteria"]) >= 3
    gate = og.edge_status()
    assert gate["go"] is False and gate["reasons"]

    # Negatif DD yazılsa bile karar pozitif büyüklüğe çevirmeli (fail-open engeli).
    neg = {**good, "max_drawdown_pct": -25.0}
    assert compute_verdict(neg)["go"] is False

    # Bozuk / eksik dosya → FAIL-CLOSED NO-GO
    path.write_text("{BOZUK", encoding="utf-8")
    assert og.edge_status()["go"] is False
    path.unlink()
    assert og.edge_status()["go"] is False

    # KRİTİK: `extra` ile GO override edilemez.
    try:
        write_edge_verdict(good, path=path, go=True)
    except ValueError:
        pass
    else:
        raise AssertionError("write_edge_verdict go= override'ı engellenmedi")
    # NaN/Inf alanelli fail-closed.

    path.write_text(json.dumps({**good, "go": True, "dsr": float("nan")}), encoding="utf-8")
    assert og.edge_status()["go"] is False
    path.unlink()


def test_permutation_null_is_zero_centered_and_varying() -> None:
    """Permütasyon/bootstrap null'u merkezlenmeli ve VARYANS göstermeli.

    Eski `rng.permutation(r)` aynı çoklu kümeden dolayı her seferinde aynı
    Sharpe'ı üretiyor, p-değeri kayan nokta gürültüsüne dönüşüyordu.
    """
    import numpy as np

    from ui.scientific import permutation_test

    rng = np.random.default_rng(7)
    r = rng.normal(0.002, 0.01, 300)  # gerçek bir edge var
    for method in ("iid", "block", "stationary"):
        out = permutation_test(r, iterations=60, method=method, block_size=20)
        assert out["available"] is True
        assert out["null_std_sr"] > 0, f"{method}: null sabit — test işlevsiz"
        assert 0 < out["p_value"] <= 1


def test_dsr_hurdle_stays_finite_with_outlier_trials() -> None:
    """Aykırı Sharpe'lar DSR eşiğini 1e15'e çıkarmamalı (gerçek veri hatası)."""
    import numpy as np

    from ui.scientific import deflated_sharpe

    rng = np.random.default_rng(11)
    trials = [rng.normal(0, 0.01, 200) for _ in range(40)]
    # Sabit seriler -> sıfır varyans -> devasa Sharpe.
    trials.append(np.full(200, 0.001))
    trials.append(np.full(200, -0.001))
    out = deflated_sharpe(trials)
    assert out["available"] is True
    assert math.isfinite(out["hurdle_sr"])
    assert abs(out["hurdle_sr"]) <= 10.0
    assert 0 <= out["dsr"] <= 1


def test_order_gate_default_deny_for_unknown_writes() -> None:
    """Bilinmeyen yazma endpoint'leri ve para çekme yolları fail-closed."""
    from ui import order_gate

    assert order_gate.guard("GET", "/open/v1/account/spot")[0] is True
    assert order_gate.guard("POST", "/open/v1/user-listen-token")[0] is True
    assert order_gate.guard("POST", "/open/v1/orders")[0] is False
    assert order_gate.guard("POST", "/open/v1/withdraw")[0] is False
    assert order_gate.guard("DELETE", "/open/v1/transfer/1")[0] is False
    assert order_gate.guard("POST", "/unknown/anything")[0] is False
