# -*- coding: utf-8 -*-
"""KAĞIT ÜSTÜ DENEY PLANI — Meta ::DEV44.

GO açık hesap raporundaki (::DEV43) 7 eşiğin her biri için hangi
backtest/walk-forward ayarının, hangi veri aralığının ve kaç denemenin
gerektiğini, doldurulabilir bir kanıt şablonuyla birlikte tanımlar.

HARD RULES:
    * Plan SALT OKUNUR ve DETERMİNİSTİKTİR — rastgelelik/canlı saat YOK.
    * `auto_run=False`, `live_allowed=False`, `go=False`, `verdict="NO-GO"`
      sabittir. Hiçbir deneme OTOMATİK ÇALIŞTIRILMAZ; karar kullanıcıdadır.
    * Yalnızca maliyet SONRASI NET sonuçlar kanıt sayılır; brüt kâr iddiası YOK.
    * Emir/para hareketi/secret YOK.
"""
from __future__ import annotations

from typing import Any

VERSION = "1.0"

# Doldurulabilir kanıt şablonu — her deneme bu alanları doldurmak zorundadır.
EVIDENCE_TEMPLATE: dict[str, Any] = {
    "run_id": "",
    "at": "",
    "config_hash": "",
    "data_window": {"symbol": "", "timeframe": "", "start": "", "end": ""},
    "walk_forward": {"folds": 0, "purged_bars": 0, "embargo_bars": 0},
    "trials": 0,
    "net_after_fee": None,
    "hodl_delta": None,
    "dsr": None,
    "pbo": None,
    "oos_expectancy": None,
    "trades": 0,
    "max_drawdown_pct": None,
    "fingerprint": "",
    "verdict": "NO-GO",
    "live_allowed": False,
    "auto_run": False,
    "filled_by": "",   # kullanıcı / paper-only runner
    "notes": "",
    # ::DEV48 — hangi GO eşiğine kanıt olduğu (opsiyonel; boşsa metrikten çıkarılır).
    "criterion": "",
}

# 7 eşik → deney planı. Tüm ayarlar öneridir; otomatik çalıştırma YOK.
EXPERIMENTS: tuple[dict[str, Any], ...] = (
    {
        "code": "DSR ≥ 0.95",
        "title": "Deflated Sharpe Ratio eşiği",
        "objective": "Çoklu deneme yanlılığı düzeltilmiş Sharpe'ı 0.95 üzerine çıkarmak.",
        "backtest": {"engine": "paper_only", "fee_bps": 25, "slippage_bps": 10,
                     "net_only": True, "live": False},
        "walk_forward": {"folds": 12, "purged_bars": 24, "embargo_bars": 24,
                         "anchored": False},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "2021-01-01", "end": "2025-12-31",
                        "min_bars": 10000},
        "trials": 200,
        "success_criterion": "dsr >= 0.95",
        "evidence_fields": ["config_hash", "data_window", "trials", "dsr",
                            "net_after_fee", "fingerprint"],
    },
    {
        "code": "PBO < 0.10",
        "title": "Backtest overfitting olasılığı",
        "objective": "Combinatorial cross-validation ile PBO'yu 0.10 altına indirmek.",
        "backtest": {"engine": "paper_only", "cscvd": True, "net_only": True,
                     "live": False},
        "walk_forward": {"splits": 16, "combinations": "all",
                         "antithetic": True, "embargo_bars": 24},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "2021-01-01", "end": "2025-12-31",
                        "min_bars": 10000},
        "trials": 64,
        "success_criterion": "pbo < 0.10",
        "evidence_fields": ["config_hash", "data_window", "trials", "pbo",
                            "net_after_fee", "fingerprint"],
    },
    {
        "code": "OOS NET expectancy > 0",
        "title": "Out-of-sample NET beklenti",
        "objective": "Eğitimde hiç kullanılmamış holdout'ta maliyet sonrası NET>0 elde etmek.",
        "backtest": {"engine": "paper_only", "holdout_never_trained": True,
                     "net_only": True, "live": False},
        "walk_forward": {"folds": 8, "holdout_last_pct": 20,
                         "purged_bars": 24, "embargo_bars": 24},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "2021-01-01", "end": "2025-12-31",
                        "min_bars": 10000},
        "trials": 30,
        "success_criterion": "oos_expectancy > 0",
        "evidence_fields": ["config_hash", "data_window", "trials",
                            "oos_expectancy", "net_after_fee", "fingerprint"],
    },
    {
        "code": "İşlem sayısı ≥ 30",
        "title": "İstatistiksel örneklem büyüklüğü",
        "objective": "Holdout'ta en az 30 NET işleme ulaşarak örneklem eşiğini geçmek.",
        "backtest": {"engine": "paper_only", "net_only": True,
                     "live": False, "min_trades_target": 30},
        "walk_forward": {"folds": 8, "holdout_last_pct": 20,
                         "embargo_bars": 24},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "2020-01-01", "end": "2025-12-31",
                        "min_bars": 14000},
        "trials": 30,
        "success_criterion": "trades >= 30",
        "evidence_fields": ["config_hash", "data_window", "trials", "trades",
                            "net_after_fee", "fingerprint"],
    },
    {
        "code": "Maks drawdown ≤ %20",
        "title": "Risk / drawdown sınırı",
        "objective": "Pozisyon boyutu ve risk overlay ile maks drawdown'ı %20 altında tutmak.",
        "backtest": {"engine": "paper_only", "position_size_pct": 1.0,
                     "max_dd_stop_pct": 20.0, "net_only": True, "live": False},
        "walk_forward": {"folds": 12, "purged_bars": 24, "embargo_bars": 24},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "2021-01-01", "end": "2025-12-31",
                        "min_bars": 10000},
        "trials": 50,
        "success_criterion": "max_drawdown_pct <= 20.0",
        "evidence_fields": ["config_hash", "data_window", "trials",
                            "max_drawdown_pct", "net_after_fee", "fingerprint"],
    },
    {
        "code": "Veri taze",
        "title": "Veri akışı tazeliği",
        "objective": "300 sn tazelik eşiğini sürekli doğrulamak (backtest değil, canlı izleme).",
        "backtest": {"engine": "none", "reason": "veri sağlığı kontrolüdür",
                     "live": False},
        "walk_forward": {"folds": 0, "continuous": True},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "sürekli", "end": "sürekli", "max_age_sec": 300},
        "trials": 0,
        "success_criterion": "freshness == TAZE and age_sec <= 300",
        "evidence_fields": ["at", "data_window", "fingerprint"],
    },
    {
        "code": "Regresyon alarmı yok",
        "title": "Regresyon / bozulma izleme",
        "objective": "Kaydırmalı pencerelerde regresyon alarmı üretmemek.",
        "backtest": {"engine": "paper_only", "rolling_check": True,
                     "net_only": True, "live": False},
        "walk_forward": {"rolling_windows": 30, "embargo_bars": 24},
        "data_window": {"symbol": "BTC_TRY", "timeframe": "4h",
                        "start": "2021-01-01", "end": "2025-12-31",
                        "min_bars": 10000},
        "trials": 30,
        "success_criterion": "regression_alerts == 0",
        "evidence_fields": ["config_hash", "data_window", "trials",
                            "fingerprint"],
    },
)


def snapshot() -> dict[str, Any]:
    """Planı döndürür — GO vermez, otomatik çalıştırma YOK, salt okunur."""
    return {
        "ok": True, "go": False, "verdict": "NO-GO",
        "live_allowed": False, "auto_run": False, "version": VERSION,
        "experiments": [dict(e) for e in EXPERIMENTS],
        "experiment_count": len(EXPERIMENTS),
        "total_trials": sum(int(e["trials"]) for e in EXPERIMENTS),
        "evidence_template": {k: (dict(v) if isinstance(v, dict) else v)
                              for k, v in EVIDENCE_TEMPLATE.items()},
        "reason": ("kağıt üstü plandır; hiçbir deneme otomatik çalıştırılmaz, "
                   "GO kararı kullanıcıdadır, canlı işlem YOK"),
    }


def validate_evidence(evidence: Any) -> dict[str, Any]:
    """Kanıt şablonunu doğrular (fail-closed). Hiçbir şey çalıştırmaz."""
    if not isinstance(evidence, dict):
        return {"ok": False, "reason": "kanıt_bicimi", "live_allowed": False}
    missing = [k for k in EVIDENCE_TEMPLATE
               if k not in evidence and k not in ("filled_by", "notes",
                                                  "criterion")]
    bad_flags = []
    for key in ("live_allowed", "auto_run"):
        if evidence.get(key) is not False:
            bad_flags.append(key)
    if str(evidence.get("verdict", "")).upper() != "NO-GO":
        bad_flags.append("verdict")
    ok = not missing and not bad_flags
    return {"ok": ok,
            "reason": "eksik:" + ",".join(missing) if missing else
                      (" Bayrak ihlali:" + ",".join(bad_flags) if bad_flags else "tam"),
            "missing": missing, "bad_flags": bad_flags,
            "live_allowed": False}
