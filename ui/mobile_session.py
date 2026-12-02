# -*- coding: utf-8 -*-
"""MOBİL OTURUM — kullanıcı adı/şifre ile giriş, imzalı taşıyıcı anahtar.

Şifre ASLA saklanmaz/taşınmaz; yalnızca yerel HMAC ile imzalanmış kullanıcı adı
ve son kullanma zamanı taşınır. API anahtarı/gateway YOK, gerçek emir YOK.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any

from ui import auth

SECRET_FILE = Path(auth.USERS_DIR) / "mobile_session_secret"
REVOKE_FILE = Path(auth.USERS_DIR) / "mobile_revoked.json"
TTL_SEC = 8 * 3600  # ::DEV94 — 7 günden 8 saate indirildi (Gemini incelemesi)


def _secret() -> bytes:
    try:
        if SECRET_FILE.exists():
            v = SECRET_FILE.read_bytes().strip()
            if len(v) >= 32:
                return v
        SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        key = secrets.token_hex(32).encode("ascii")
        fd, tmp = tempfile.mkstemp(prefix=SECRET_FILE.name + ".",
                                   dir=str(SECRET_FILE.parent))
        with os.fdopen(fd, "wb") as fh:
            fh.write(key)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, SECRET_FILE)
        return key
    except OSError:
        return b""  # fail-closed


def _sign(payload: str, key: bytes) -> str:
    return hmac.new(key, payload.encode("ascii"), hashlib.sha256).hexdigest()[:20]


def make_token(user: str) -> str:
    body = json.dumps({"u": str(user).lower(), "e": int(time.time()) + TTL_SEC},
                      separators=(",", ":"), sort_keys=True)
    payload = base64.urlsafe_b64encode(body.encode("utf-8")).decode("ascii").rstrip("=")
    return f"{payload}.{_sign(payload, _secret())}"


def _token_id(token: str) -> str:
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()[:16]


def _revoked() -> set[str]:
    try:
        data = json.loads(REVOKE_FILE.read_text(encoding="utf-8"))
        return set(str(x) for x in data) if isinstance(data, list) else set()
    except (OSError, ValueError):
        return set()


def revoke(token: str) -> bool:
    """Çıkışta oturumu SUNUCUDA iptal eder (yeniden kullanılamaz)."""
    if not token:
        return False
    try:
        ids = _revoked()
        ids.add(_token_id(token))
        REVOKE_FILE.parent.mkdir(parents=True, exist_ok=True)
        REVOKE_FILE.write_text(json.dumps(sorted(ids)), encoding="utf-8")
        return True
    except OSError:
        return False


def verify_token(token: str) -> str | None:
    """Geçerliyse kullanıcı adı, değilse None (fail-closed)."""
    key = _secret()
    if not key or not isinstance(token, str) or "." not in token:
        return None
    if _token_id(token) in _revoked():
        return None
    payload, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(_sign(payload, key), sig):
        return None
    try:
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        data = json.loads(raw.decode("utf-8"))
        user = str(data.get("u") or "")
        if int(data.get("e", 0)) <= int(time.time()) or not user:
            return None
    except (ValueError, TypeError, UnicodeDecodeError):
        return None
    if user == "misafir" or user not in auth._load_accounts():
        return None
    return user


def login(username: str, password: str) -> dict[str, Any]:
    """Kullanıcı adı+şifre doğrular; başarısızda fail-closed."""
    try:
        user = auth.login(username, password)
    except Exception:
        return {"ok": False, "reason": "giris_basarisiz", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "user": user, "token": make_token(user),
            "expires_in": TTL_SEC, "go": False, "verdict": "NO-GO",
            "live_allowed": False}
