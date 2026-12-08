"""
F2.5 — HAFTALIK İNSAN DENETİMİ (go gate).

Bot kendi kararını kendi onaylayamaz: altı kontrol maddesi bir İNSAN tarafından
incelenip imzalanmadıysa GO kapalıdır (fail-closed). İmza geçmişi
``users/weekly_audit.jsonl`` içine YALNIZCA EKLENİR; geçmiş satır değiştirilmez.

HARD RULES: emir YOK, ağ/borsa çağrısı YOK, secret YOK. Bu modül yalnızca yerel
denetim kaydını okur/yazar; edge verdict'e kendisi MÜDAHALE ETMEZ — ``go_gate()``
ve ``report()`` koordinatörün kullanımına sunulur.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from ui import auth

if TYPE_CHECKING:
    from pathlib import Path

AUDIT_NAME = "weekly_audit.jsonl"
MAX_AGE_DAYS = 7

# Altı zorunlu insan kontrolü — eksik madde imzalanamaz.
CHECKLIST: tuple[str, ...] = (
    "reject_reasons",
    "halt_reasons",
    "unknown_count",
    "reconciliation_mismatch",
    "exchange_api_change",
    "abnormal_drawdown",
)
CHECKLIST_LABELS: dict[str, str] = {
    "reject_reasons": "Ret nedenleri incelendi",
    "halt_reasons": "HALT nedenleri incelendi",
    "unknown_count": "UNKNOWN emir sayısı incelendi",
    "reconciliation_mismatch": "Reconciliation uyuşmazlığı kontrol edildi",
    "exchange_api_change": "Borsa API değişikliği kontrol edildi",
    "abnormal_drawdown": "Anormal drawdown incelendi",
}
_LABEL_TO_ID = {label: key for key, label in CHECKLIST_LABELS.items()}

_SIGN_LOCK = threading.Lock()


# ------------------------------------------------------------------ yardımcı
def _path() -> Path:
    """Dosya yolu HER ÇAĞRIDA auth.USERS_DIR'den türetilir (test sandbox'u)."""
    return auth.USERS_DIR / AUDIT_NAME


def _as_date(value: Any = None) -> date:
    if value is None:
        return date.today()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return date.today()
    return datetime.fromisoformat(text).date()


def _as_datetime(value: Any = None) -> datetime:
    if value is None:
        return datetime.now()
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    text = str(value).strip()
    if not text:
        return datetime.now()
    return datetime.fromisoformat(text)


def _records() -> list[dict[str, Any]]:
    """Append-only kaydı oku; bozuk satırlar atlanır (uydurma/yeniden yazma yok)."""
    try:
        raw = _path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows: list[dict[str, Any]] = []
    for line in raw:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def _record_day(row: Mapping[str, Any]) -> date | None:
    raw = row.get("date") or row.get("day") or row.get("at")
    if raw is None:
        return None
    text = str(raw)
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        try:
            return datetime.fromisoformat(text).date()
        except ValueError:
            return None


def _clean_result(value: Any) -> Any:
    """Sonuç değerini JSON'a güvenli, sınırlı biçime indirger."""
    if isinstance(value, Mapping):
        return {str(k)[:100]: _clean_result(v) for k, v in list(value.items())[:100]}
    if isinstance(value, (list, tuple)):
        return [_clean_result(v) for v in list(value)[:100]]
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    return str(value)[:2000]


def _normalize_results(results: Any) -> dict[str, Any]:
    if not isinstance(results, Mapping):
        raise ValueError("denetim sonuçları bir eşleme (sözlük) olmalı")
    out: dict[str, Any] = {}
    for key, value in results.items():
        name = str(key)
        out[_LABEL_TO_ID.get(name, name)] = _clean_result(value)
    missing = [item for item in CHECKLIST if item not in out]
    if missing:
        raise ValueError("eksik denetim maddeleri: " + ", ".join(missing))
    return out


def _results_complete(results: Any) -> bool:
    if not isinstance(results, Mapping):
        return False
    keys = {str(k) for k in results}
    return set(CHECKLIST) <= keys or set(CHECKLIST_LABELS.values()) <= keys


def _unsigned_reason(rows: list[dict[str, Any]]) -> str:
    return "imzalı haftalık denetim kaydı yok" if not rows else "son kayıt imzalanmamış"


# --------------------------------------------------------------------- API
def status_detail(now: Any = None) -> dict[str, Any]:
    """İmzalı + taze kaydın ayrıntısı (UI/koordinatör için, fail-closed)."""
    today = _as_date(now)
    rows = _records()
    signed = [row for row in rows
              if bool(row.get("signed")) and str(row.get("actor") or "").strip()]
    if not signed:
        return {
            "ok": False, "exists": False, "fresh": False, "age_days": None,
            "date": None, "actor": None, "results": {}, "record": None,
            "reason": _unsigned_reason(rows), "records": len(rows),
        }

    last = signed[-1]
    record_day = _record_day(last)
    age = (today - record_day).days if record_day is not None else None
    base = {
        "exists": True,
        "date": record_day.isoformat() if record_day is not None else None,
        "actor": str(last.get("actor") or ""),
        "results": last.get("results") if isinstance(last.get("results"), dict) else {},
        "record": last,
        "age_days": age,
        "records": len(rows),
    }
    if age is None:
        reason = "imzalı denetim kaydının tarihi okunamadı"
    elif age < 0:
        reason = "denetim tarihi gelecekte — taze sayılmaz"
    elif age > MAX_AGE_DAYS:
        reason = (f"imzalı denetim {age} gün önce — "
                  f"{MAX_AGE_DAYS} günlük geçerlilik süresi aşıldı")
    elif not _results_complete(last.get("results")):
        reason = "imzalı denetimde eksik kontrol sonucu var"
    else:
        return {**base, "ok": True, "fresh": True, "reason": "imzalı denetim taze"}
    return {**base, "ok": False, "fresh": False, "reason": reason}


def status(now: Any = None) -> bool:
    """Taze (≤7 gün) ve imzalı haftalık denetim var mı?"""
    return bool(status_detail(now)["ok"])


def go_gate(now: Any = None) -> tuple[bool, str]:
    """Koordinatör için GO kapısı — imza yoksa/taze değilse False (fail-closed)."""
    detail = status_detail(now)
    if detail["ok"]:
        return True, "haftalık insan denetimi imzalı ve taze"
    return False, str(detail["reason"])


def sign(actor: str, results: Any, notes: str = "", *, at: Any = None) -> dict[str, Any]:
    """İNSAN imzasını append-only kayda EKLE ve kaydı döndür.

    Altı maddenin tamamı sonuçlanmak ZORUNDA; eksikse imza reddedilir. Kayıt
    state_store.mask_payload ile süzülür — gizli değerler/para ifadeleri yazılmaz.
    """
    from ui import state_store  # lazy

    who = str(actor).strip()
    if not who:
        raise ValueError("imza için insan kimliği (actor) zorunlu")
    normalized = _normalize_results(results)
    when = _as_datetime(at)
    row: dict[str, Any] = {
        "date": when.date().isoformat(),
        "at": when.strftime("%Y-%m-%dT%H:%M:%S"),
        "actor": who[:100],
        "signed": True,
        "results": normalized,
        "notes": str(notes or "")[:2000],
        "checklist": list(CHECKLIST),
        "source": "weekly_audit.sign",
        "signed_at_unix": int(time.time()),
    }
    safe = state_store.mask_payload(row)
    with _SIGN_LOCK:
        state_store.append_jsonl(_path(), safe)
    return safe


def report(now: Any = None) -> dict[str, Any]:
    """Koordinatör/UI için özet — kararı DEĞİŞTİRMEZ, yalnızca bildirir."""
    detail = status_detail(now)
    return {
        "checklist": list(CHECKLIST),
        "labels": dict(CHECKLIST_LABELS),
        "signed": bool(detail["exists"]),
        "fresh": bool(detail["fresh"]),
        "go": bool(detail["ok"]),
        "reason": str(detail["reason"]),
        "date": detail["date"],
        "actor": detail["actor"],
        "age_days": detail["age_days"],
        "results": detail["results"],
        "record": detail["record"],
        "max_age_days": MAX_AGE_DAYS,
    }
