"""ONAY ZİNCİRİ KORUMASI v2 — HMAC'li, tek kullanımlık emir izni.

F1: arka plan döngüsünün `arm_user_order(phrase_ok=True, ack_ok=True)` ile
kendini yetkilendirmesini bitirir. Onay, artık imzalı bir token'dır ve emir
ANINDA tekrar doğrulanır; nonce tek kullanımlıktır (süreçler arası kilitli).

Gizli anahtar asla loglara / arayüze / çıkışa yazılmaz."""
from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from pathlib import Path
from typing import Any

from ui import state_store

ROOT = Path(__file__).resolve().parent.parent
SECRET_FILE = ROOT / "users" / "consent_secret"
USED_FILE = ROOT / "users" / "consent_used.json"
DEFAULT_TTL_SEC = 900.0

_REQUIRED = ("user", "symbol", "side", "qty", "notional", "nonce", "expires", "iat")


def _secret() -> bytes:
    """Ortam değişkeni > yerel dosya. Dosya yoksa 32 byte üret (0600)."""
    env = os.getenv("HSC_CONSENT_SECRET", "")
    if env:
        return env.encode("utf-8")
    try:
        data = SECRET_FILE.read_bytes()
        if len(data) >= 32:
            return data
    except OSError:
        pass
    key = secrets.token_bytes(32)
    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    SECRET_FILE.write_bytes(key)
    with contextlib.suppress(OSError):
        os.chmod(SECRET_FILE, 0o600)
    return key


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str).encode("utf-8")


def sign(payload: dict[str, Any]) -> str:
    return hmac.new(_secret(), _canonical(payload), hashlib.sha256).hexdigest()


def issue(*, user: str, symbol: str, side: str, qty: float, notional: float,
          mode: str = "LIVE_SINGLE_CONSENT", edge_ok: bool = False,
          override_reason: str = "", ttl: float = DEFAULT_TTL_SEC) -> dict[str, Any]:
    """İmzalı, süreli, tek kullanımlık onay token'ı üretir."""
    now = time.time()
    payload: dict[str, Any] = {
        "user": str(user or ""),
        "symbol": str(symbol),
        "side": str(side),
        "qty": float(qty),
        "notional": float(notional),
        "mode": str(mode),
        "edge_ok": bool(edge_ok),
        "override_reason": str(override_reason or ""),
        "iat": now,
        "expires": now + float(ttl),
        "nonce": uuid.uuid4().hex,
        "v": 2,
    }
    payload["sig"] = sign(payload)
    return payload


def check(token: dict[str, Any] | None, *, user: str | None = None,
          symbol: str | None = None, side: str | None = None,
          qty: float | None = None, now: float | None = None) -> bool:
    """İmza + süre + alan eşleşmesi + edge politikasını doğrular (yazmaz)."""
    if not isinstance(token, dict):
        return False
    if any(k not in token for k in _REQUIRED):
        return False
    sig = str(token.get("sig") or "")
    body = {k: v for k, v in token.items() if k != "sig"}
    if not sig or not hmac.compare_digest(sig, sign(body)):
        return False
    try:
        expires = float(token["expires"])
        now = float(now if now is not None else time.time())
    except (TypeError, ValueError):
        return False
    if expires <= now:
        return False
    if user is not None and str(token.get("user")) != str(user):
        return False
    if symbol is not None and str(token.get("symbol")) != str(symbol):
        return False
    if side is not None and str(token.get("side")) != str(side):
        return False
    if qty is not None and abs(float(token.get("qty", 0)) - float(qty)) > 1e-12:
        return False
    # Savunma katmanı: AL emri için edge kanıtı ya da açık kayıtlı override şart.
    if str(token.get("side")) == "BUY":
        if not bool(token.get("edge_ok")) and not str(token.get("override_reason") or ""):
            return False
    return True


def is_consumed(token: dict[str, Any] | None) -> bool:
    nonce = str((token or {}).get("nonce") or "")
    if not nonce:
        return True
    try:
        data = state_store.read_json(USED_FILE, default={})
        return nonce in (data.get("nonces") or {})
    except Exception:
        return True  # fail-closed


def consume(token: dict[str, Any] | None, *, reason: str = "") -> bool:
    """Nonce'u süreçler arası kilitli işaretler. İkinci çağrı RED döner."""
    if not isinstance(token, dict) or is_consumed(token):
        return False
    nonce = str(token.get("nonce") or "")
    with state_store.locked_json(USED_FILE) as data:
        used = data.setdefault("nonces", {})
        if nonce in used:
            return False
        used[nonce] = {"at": time.time(), "reason": str(reason)[:120]}
    return True
