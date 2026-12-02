# -*- coding: utf-8 -*-
"""KAĞIT ÜSTÜ DENEY KAYIT DEFTERİ — Meta ::DEV45.

::DEV44'ün kanıt şablonunu dolduran kullanıcı kayıtlarını append-only JSONL
olarak saklar. Hiçbir backtest/deneme ÇALIŞTIRMAZ; yalnızca kullanıcının
paper-only koşusunun kanıtını denetlenebilir biçimde kaydeder.

HARD RULES:
    * `experiment_plan.validate_evidence` ile fail-closed doğrulama.
    * `go=False`, `verdict="NO-GO"`, `live_allowed=False`, `auto_run=False` sabit.
    * Yinelenen kayıt yazılmaz (deterministik ID + dedupe).
    * Yalnızca şablondaki alanlar saklanır; ek/secret alanlar atılır.
    * Emir, ağ, borsa çağrısı YOK.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from ui import auth, experiment_plan as ep

LEDGER_FILENAME = "experiment_runs.jsonl"
MAX_EVIDENCE_CHARS = 8192

# İç içe sözlüklerde yalnızca bilinen anahtarlar saklanır (secret sızıntısı YOK).
_NESTED_KEYS = {
    "data_window": ("symbol", "timeframe", "start", "end", "min_bars",
                    "max_age_sec"),
    "walk_forward": ("folds", "purged_bars", "embargo_bars", "anchored",
                     "splits", "combinations", "antithetic",
                     "holdout_last_pct", "holdout_never_trained",
                     "rolling_windows", "continuous"),
}
_SCALAR = (str, int, float, bool, type(None))


def _path(path: str | Path | None = None) -> Path:
    return Path(path) if path is not None else auth.USERS_DIR / LEDGER_FILENAME


def _clean(evidence: dict[str, Any]) -> dict[str, Any]:
    """Yalnızca şablon alanlarını, skaler/flat biçimde tutar."""
    out: dict[str, Any] = {}
    for key in ep.EVIDENCE_TEMPLATE:
        value = evidence.get(key)
        if key in _NESTED_KEYS and isinstance(value, dict):
            value = {k: v for k, v in value.items()
                     if k in _NESTED_KEYS[key] and isinstance(v, _SCALAR)}
        elif not isinstance(value, _SCALAR):
            value = None
        out[key] = value
    return out


def _identity(row: dict[str, Any]) -> str:
    raw = "|".join(str(row.get(k, "")) for k in
                   ("run_id", "config_hash", "fingerprint", "at", "data_window"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _read(path: str | Path | None = None) -> list[dict[str, Any]]:
    p = _path(path)
    if not p.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def record(evidence: Any, actor: str = "user",
           path: str | Path | None = None) -> dict[str, Any]:
    """Şablonu doğrular ve (geçerliyse) append-only kaydeder. Yürütme YOK."""
    v = ep.validate_evidence(evidence)
    if not v["ok"]:
        return {"ok": False, "reason": v["reason"], "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    if not isinstance(evidence, dict):
        return {"ok": False, "reason": "kanıt_bicimi", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    try:
        if len(json.dumps(evidence, ensure_ascii=False, default=str)) > MAX_EVIDENCE_CHARS:
            return {"ok": False, "reason": "kanit_cok_buyuk", "go": False,
                    "verdict": "NO-GO", "live_allowed": False}
    except (TypeError, ValueError):
        return {"ok": False, "reason": "kanit_json_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}

    row = _clean(evidence)
    row["verdict"] = "NO-GO"
    row["live_allowed"] = False
    row["auto_run"] = False
    row["at"] = row.get("at") or time.strftime("%Y-%m-%dT%H:%M:%S")
    row["ts"] = time.time()
    row["actor"] = str(actor)[:40]
    row["id"] = _identity(row)

    existing = _read(path)
    if any(r.get("id") == row["id"] for r in existing):
        return {"ok": True, "duplicate": True, "id": row["id"], "go": False,
                "verdict": "NO-GO", "live_allowed": False,
                "reason": "ayni kayit zaten var (tekrar yazilmadi)"}

    p = _path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return {"ok": True, "duplicate": False, "id": row["id"], "go": False,
            "verdict": "NO-GO", "live_allowed": False,
            "reason": "kanit kaydedildi; hicbir deneme calistirilmadi"}


def recent(limit: int = 20,
           path: str | Path | None = None) -> list[dict[str, Any]]:
    rows = _read(path)
    keys = ("id", "at", "run_id", "config_hash", "trials", "net_after_fee",
            "dsr", "pbo", "oos_expectancy", "trades", "max_drawdown_pct",
            "fingerprint", "verdict", "live_allowed", "auto_run", "actor",
            "criterion")
    return [{k: r.get(k) for k in keys} for r in list(reversed(rows))[:max(1, int(limit))]]


def snapshot(limit: int = 20,
             path: str | Path | None = None) -> dict[str, Any]:
    runs = recent(limit, path)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "live_allowed": False, "auto_run": False,
            "count": len(_read(path)), "runs": runs,
            "evidence_template": {k: (dict(v) if isinstance(v, dict) else v)
                                  for k, v in ep.EVIDENCE_TEMPLATE.items()},
            "reason": ("kullanici kaniti append-only kayitta; otomatik calistirma "
                       "YOK, GO karari kullanicioda")}


def audit(path: str | Path | None = None) -> dict[str, Any]:
    rows = _read(path)
    flags_ok = all(r.get("go") is not True and
                   r.get("live_allowed") is False and
                   r.get("auto_run") is False for r in rows)
    return {"ok": flags_ok, "go": False, "verdict": "NO-GO",
            "records": len(rows), "live_allowed": False}
