"""P0-66 — mobil onay/durdurma uçlarının kimlik, rol, CSRF ve bayrak katmanı.

Varsayılan KAPALI: config.yaml ``mobile_actions`` bölümü yoksa/bozuksa tüm
uçlar 403 döner. Kimlik başlığı: ``X-HSC-Token`` (mevcut hsc_http.dart
katmanıyla aynı). Çerezle yazma kabul edilmez (CSRF). Kaynak (Origin/Referer)
varsa istek host'u veya localhost ile eşleşmelidir.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "config.yaml"


def flags(config_path: Path | str | None = None) -> dict[str, Any]:
    out = {"enabled": False, "order_approval": False, "kill_switch": False,
           "allowed_roles": ["admin"]}
    try:
        import yaml
        p = Path(config_path) if config_path is not None else CONFIG_PATH
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        sec = data.get("mobile_actions") if isinstance(data, dict) else None
        if not isinstance(sec, dict):
            return out
        out["enabled"] = sec.get("enabled") is True
        out["order_approval"] = sec.get("order_approval") is True
        out["kill_switch"] = sec.get("kill_switch") is True
        roles = sec.get("allowed_roles")
        if isinstance(roles, list) and roles:
            out["allowed_roles"] = [str(x).strip().lower() for x in roles if str(x).strip()]
    except Exception:
        pass
    return out


def _csrf_ok(headers: Any, host_header: str = "") -> bool:
    """Tarayıcı kökenli yazma isteklerinde kaynak host kontrolü."""
    for name in ("origin", "referer"):
        val = headers.get(name)
        if not val:
            continue
        try:
            h = (urlparse(str(val)).hostname or "").lower()
        except Exception:
            return False
        if not h:
            return False
        req_host = str(host_header or "").split(":", 1)[0].lower()
        if h in ("localhost", "127.0.0.1") or (req_host and h == req_host):
            continue
        return False
    return True


async def _token_user(token: str) -> str | None:
    """Oturum token'ı → kullanıcı adı (iki mevcut kaynak, fail-closed)."""
    if not token:
        return None
    # 1) ui.mobile_session (HMAC'li, /mobile_auth/login)
    try:
        from ui import mobile_session
        u = mobile_session.verify_token(token)
        if u:
            return str(u)
    except Exception:
        pass
    # 2) /auth/login DB oturumu (mobile_auth_tokens)
    try:
        from app.services.install_bridge import mobile_auth_service
        from app.core.database import get_session
        from sqlalchemy import text
        token_hash = hashlib.sha256(str(token).encode()).hexdigest()
        if getattr(mobile_auth_service, "_hash_token", None) is not None:
            token_hash = mobile_auth_service._hash_token(token)
        async with get_session() as session:
            r = await session.execute(
                text("SELECT username FROM mobile_auth_tokens "
                     "WHERE token_hash = :h AND expires_at > :now"),
                {"h": token_hash, "now": datetime.now(timezone.utc)})
            row = r.fetchone()
            if row and row[0]:
                return str(row[0])
    except Exception:
        pass
    return None


def _role_of(user: str) -> str:
    """Hesap kaydındaki rol; kayıt yok/rol yoksa 'user' (fail-closed)."""
    try:
        from ui import auth
        rec = (auth._load_accounts() or {}).get(str(user))
        if isinstance(rec, dict):
            return str(rec.get("role") or "user").strip().lower()
    except Exception:
        pass
    return "user"


def guard_request(request: Any, feature: str, *, write: bool = False,
                  flags_fn: Any = None) -> tuple[dict[str, Any] | None, Any, tuple[int, str] | None]:
    """Senkron ön kontrol: bayrak, CSRF, başlık varlığı.
    Dönüş: (user_or_none, token, (status, reason) | None). Token doğrulama async."""
    f = (flags_fn or flags)()
    if not f.get("enabled") or not f.get(feature):
        return None, "", (403, "ozellik_kapali")
    if write:
        token = str(request.headers.get("x-hsc-token") or "").strip()
        if not token:
            return None, "", (401, "kimlik_gerekli")
        if not _csrf_ok(request.headers, request.headers.get("host", "")):
            return None, "", (403, "csrf_reddi")
        return None, token, None
    token = str(request.headers.get("x-hsc-token") or "").strip()
    if not token:
        return None, "", (401, "kimlik_gerekli")
    if not _csrf_ok(request.headers, request.headers.get("host", "")):
        return None, "", (403, "csrf_reddi")
    return None, token, None
