"""
EMİR BÜTÜNLÜĞÜ — intent_id / clientOrderId / durum makinesi / mutabakat.

Ekli MUST-HAVE dosyası Bölüm 5. HARD RULES: emir YOK, ağ çağrısı YOK,
secret/finansal bilgi log'a YAZILMAZ.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any

from ui import auth

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "order_intents.jsonl"
# Kapı 5 — mutabakat durumu. conftest bu Path alanını otomatik sandbox'a
# yönlendirir; testler ayrıca doğrudan tmp_path'e monkeypatch edebilir.
RECON_STATE = ROOT / "users" / "reconciliation_state.json"

# Durum makinesi — geçersiz geçişler reddedilir.
TRANSITIONS: dict[str, set[str]] = {
    "INTENT": {"SENT", "REJECTED"},
    "SENT": {"ACK", "UNKNOWN", "REJECTED"},
    "ACK": {"OPEN", "PARTIAL", "FILLED", "CANCELLED", "UNKNOWN"},
    "OPEN": {"PARTIAL", "FILLED", "CANCELLED", "UNKNOWN"},
    "PARTIAL": {"PARTIAL", "FILLED", "CANCELLED", "UNKNOWN"},
    "UNKNOWN": {"ACK", "OPEN", "PARTIAL", "FILLED", "CANCELLED"},
    "FILLED": set(),
    "CANCELLED": set(),
    "REJECTED": set(),
}
TERMINAL = {"FILLED", "CANCELLED", "REJECTED"}


def intent_id(strategy: str, symbol: str, bar_time: str | int | float,
              side: str, account: str = "default") -> str:
    """Deterministik niyet kimliği — retry/çökme sonrası AYNI KALIR.

    Saat veya rastgele sayı KULLANILMAZ; aynı bar/strateji/taraf aynı id'yi üretir.
    """
    basis = "|".join(str(x) for x in (strategy, symbol, bar_time, side, account))
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:32]


def client_order_id(intent: str) -> str:
    """Binance TR için güvenli clientOrderId (özel prefix reddedilir, 32 hex)."""
    return intent[:32]


def is_valid_transition(old: str, new: str) -> bool:
    return new in TRANSITIONS.get(str(old).upper(), set())


def transition(current: str, new: str) -> tuple[bool, str]:
    if not is_valid_transition(current, new):
        return False, f"invalid_transition:{current}->{new}"
    return True, new


def record(intent: str, event: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
    """Append-only emir niyeti kaydı. Secret / bakiye / K/Z YAZILMAZ."""
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "intent_id": intent, "event": event}
    if detail:
        row["detail"] = {k: v for k, v in detail.items()
                         if k in ("state", "client_order_id", "order_id", "symbol",
                                  "side", "reason_code", "filled_qty", "attempt")}
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    except Exception:
        pass
    return row


def backoff(attempt: int, base: float = 0.5, cap: float = 8.0) -> float:
    """Üstel backoff + deterministic jitter (pillow: attempt başına sabit sapma)."""
    a = max(int(attempt), 0)
    raw = min(cap, base * (2 ** a))
    jitter = ((a * 37) % 100) / 1000.0
    return round(raw + jitter, 3)


def reconcile(local: dict[str, Any], exchange: dict[str, Any]) -> dict[str, Any]:
    """Borsa doğru kabul edilir; yerel state ona göre düzeltilir.

    Uyuşmazlık varsa `drift=True` — gateway yeni emri engeller (HALT).
    """
    lq = float(local.get("qty", 0) or 0)
    eq = float(exchange.get("qty", 0) or 0)
    lo = float(local.get("open_orders", 0) or 0)
    eo = float(exchange.get("open_orders", 0) or 0)
    drift = abs(lq - eq) > 1e-9 or int(lo) != int(eo)
    return {
        "drift": drift,
        "qty_local": lq, "qty_exchange": eq,
        "open_local": int(lo), "open_exchange": int(eo),
        "corrected": {"qty": eq, "open_orders": int(eo)},
    }


# ------------------------------------------------------------- Kapı 5 mutabakat
# Yalnızca YEREL durum yazılır: bakiye / K-Z / adet / emir No ASLA kaydedilmez.
_RECON_RECONCILED = "RECONCILED"
_RECON_DRIFT = "DRIFT_UNRESOLVED"
_RECON_NOT_REQUIRED = "NOT_REQUIRED"


def reconciliation_state() -> dict[str, Any]:
    """Kalıcı mutabakat durumunu okur; bozuksa FAIL-CLOSED boş sözlük."""
    from ui import state_store  # lazy — saf yerel I/O, ağ YOK

    data = state_store.read_json(RECON_STATE, default={})
    return data if isinstance(data, dict) else {}


def mark_reconciled(exchange_snapshot: dict[str, Any],
                    local_snapshot: dict[str, Any]) -> dict[str, Any]:
    """Borsa anlık görüntüsünü doğru kabul edip mutabakatı KAYDEDER.

    Sapma varsa durum ``DRIFT_UNRESOLVED`` olur ve gateway yeni emri RED eder.
    Sayısal değerler diske YAZILMAZ — yalnızca sapma var/yok bilgisi tutulur.
    """
    from ui import state_store  # lazy — atomic_write_json

    result = reconcile(local_snapshot, exchange_snapshot)
    drift = bool(result["drift"])
    state = {
        "status": _RECON_DRIFT if drift else _RECON_RECONCILED,
        "drift": drift,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "reason": "position_drift" if drift else "exchange_verified",
    }
    state_store.atomic_write_json(RECON_STATE, state)
    return state


def mark_not_required() -> dict[str, Any]:
    """Paper mod için yerel kayıt — AĞ ÇAĞRISI YOK, gerçek mutabakat değil."""
    from ui import state_store  # lazy — atomic_write_json

    state = {
        "status": _RECON_NOT_REQUIRED,
        "drift": False,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "reason": "paper_mode_no_live_reconciliation_required",
    }
    state_store.atomic_write_json(RECON_STATE, state)
    return state


def require_reconciliation() -> tuple[bool, str]:
    """(ok, reason). Hiç mutabakat yapılmadıysa veya sapma çözülmediyse False."""
    state = reconciliation_state()
    status = str(state.get("status") or "").upper()
    drift = bool(state.get("drift", True))
    if not status:
        return False, "never_reconciled"
    if status == _RECON_RECONCILED and not drift:
        return True, "reconciled"
    if status == _RECON_NOT_REQUIRED and not drift:
        return True, "not_required"
    if status == _RECON_DRIFT or drift:
        return False, "drift_unresolved"
    return False, "never_reconciled"


def filled_qty(payload: dict[str, Any] | None) -> float:
    """executedQty / cumQty — istenen adet ASLA kullanılmaz."""
    if not isinstance(payload, dict):
        return 0.0
    body = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    for key in ("executedQty", "cumQty", "executed_quantity"):
        try:
            v = float(body.get(key, 0) or 0)
            if math.isfinite(v):
                return v
        except (TypeError, ValueError):
            continue
    return 0.0
