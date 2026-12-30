# HSC Borsa Analiz - Install Bridge & Mobile Auth
# Windows↔Mobile secure pairing via one-time tokens
import asyncio
import hashlib
import logging
import secrets
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any

from sqlalchemy import text

from app.core.config import settings
from app.core.database import (
    get_session,
    InstallBridgeToken,
    MobileAuthToken,
)

logger = logging.getLogger(__name__)


class InstallBridgeService:
    """Manages one-time installation bridge tokens."""

    def __init__(self):
        self.config = settings.install_bridge

    def _generate_token(self) -> str:
        """Generate cryptographically secure token."""
        return secrets.token_urlsafe(32)

    def _generate_sha256(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def _build_sms_uri(self, token: str, target: str, phone: str) -> str:
        """Build SMS URI for mobile handoff."""
        params = {
            "token": token,
            "target": target,
        }
        # For Android: intent:// URI scheme (paket = app/build.gradle.kts applicationId)
        return f"intent://install?{urllib.parse.urlencode(params)}#Intent;scheme=hsc;package=com.example.hsc_borsa_analiz;end"

    async def create_token(
        self,
        target: str,
        phone: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new installation bridge token."""
        # Clean expired tokens
        await self._cleanup_expired()

        # Check active token limit
        active_count = await self._count_active()
        if active_count >= self.config.max_active_tokens:
            # Remove oldest used/expired
            await self._remove_oldest()

        token = self._generate_token()
        sha256 = self._generate_sha256(token)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=self.config.token_ttl_seconds)

        async with get_session() as session:
            bridge = InstallBridgeToken(
                token=token,
                target=target,
                phone=phone,
                sha256=sha256,
                expires_at=expires_at,
            )
            session.add(bridge)
            await session.commit()
            await session.refresh(bridge)

        sms_uri = self._build_sms_uri(token, target, phone or "")

        return {
            "url": f"/install?token={token}&target={target}",
            "sms_uri": sms_uri,
            "smsUri": sms_uri,
            "token": token,
            "target": target,
            "phone": phone or "",
            "sha256": sha256,
            "expires_in": self.config.token_ttl_seconds,
            "expiresIn": self.config.token_ttl_seconds,
            "steps": ["Bağlantıyı açın", "Uygulamayı kurun",
                      "Telefonunuzdan onaylayın"],
            "verdict": "NO-GO",
            "live_allowed": False,
            "auto_run": False,
            "requires_user_consent": True,
        }

    async def verify_token(self, token: str) -> Optional[InstallBridgeToken]:
        """Verify and consume a token."""
        sha256 = self._generate_sha256(token)

        async with get_session() as session:
            result = await session.execute(
                text("""
                    SELECT * FROM install_bridge_tokens
                    WHERE sha256 = :sha256 AND used = 0 AND expires_at > :now
                """),
                {"sha256": sha256, "now": datetime.now(timezone.utc)},
            )
            row = result.fetchone()
            result.close()

            if not row:
                return None

            bridge = InstallBridgeToken(**dict(row._mapping))
            bridge.used = True
            bridge.used_at = datetime.now(timezone.utc)
            await session.commit()

        return bridge

    async def get_status(self) -> Dict[str, Any]:
        """Get installation bridge status (Dart sözleşmesi: counts/total/items)."""
        async with get_session() as session:
            result = await session.execute(
                text("SELECT target, used, expires_at FROM install_bridge_tokens "
                     "ORDER BY id DESC LIMIT 20")
            )
            rows = result.fetchall()
            result.close()

            active = 0
            used = 0
            expired = 0
            items = []
            now = datetime.now(timezone.utc)

            for row in rows:
                is_expired = bool(row.expires_at and row.expires_at < now)
                if row.used:
                    used += 1
                elif is_expired:
                    expired += 1
                else:
                    active += 1
                items.append({
                    "target": row.target,
                    "used": bool(row.used),
                    "expired": is_expired,
                    "expires_at": row.expires_at.isoformat()
                    if hasattr(row.expires_at, "isoformat") else str(row.expires_at),
                })

            return {
                "active": active,
                "used": used,
                "expired": expired,
                "counts": {"geçerli": active, "kullanıldı": used,
                           "süresi doldu": expired},
                "total": active + used + expired,
                "items": items,
                "verdict": "NO-GO",
                "live_allowed": False,
                "auto_run": False,
            }

    async def _cleanup_expired(self) -> None:
        async with get_session() as session:
            await session.execute(
                text("DELETE FROM install_bridge_tokens WHERE expires_at < :now"),
                {"now": datetime.now(timezone.utc)},
            )
            await session.commit()

    async def _count_active(self) -> int:
        async with get_session() as session:
            result = await session.execute(
                text("SELECT COUNT(*) FROM install_bridge_tokens WHERE used = 0 AND expires_at > :now"),
                {"now": datetime.now(timezone.utc)},
            )
            value = result.scalar()
            result.close()
            return value or 0

    async def _remove_oldest(self) -> None:
        async with get_session() as session:
            await session.execute(
                text("DELETE FROM install_bridge_tokens WHERE id IN "
                     "(SELECT id FROM install_bridge_tokens ORDER BY created_at LIMIT 1)")
            )
            await session.commit()


class MobileAuthService:
    """Mobile authentication with token-based sessions."""

    def __init__(self):
        self.config = settings.mobile_auth

    def _hash_token(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def _generate_token(self) -> str:
        return secrets.token_urlsafe(32)

    async def login(self, username: str, password: str) -> Optional[str]:
        """Verify credentials and issue token.

        Kimlik doğrulama TEK kaynaktan: ``ui.auth`` hesap defteri
        (PBKDF2). Kodda gömülü kullanıcı/şifre YOKTUR.
        """
        # Önce kilit kontrolü (yanlış denemeler kilitlenmeyi erken yakalasın)
        if await self._is_locked(username):
            return None
        try:
            from ui import auth as _ui_auth

            _ui_auth.login(username, password)
        except Exception:
            await self._record_failed_attempt(username)
            return None

        # Generate session token
        token = self._generate_token()
        token_hash = self._hash_token(token)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=self.config.token_ttl_hours)

        async with get_session() as session:
            auth = MobileAuthToken(
                username=username,
                token_hash=token_hash,
                expires_at=expires_at,
                failed_attempts=0,
            )
            session.add(auth)
            await session.commit()

        logger.info(f"Mobile login: {username}")
        return token

    async def verify_token(self, token: str) -> bool:
        """Verify mobile auth token."""
        token_hash = self._hash_token(token)

        async with get_session() as session:
            result = await session.execute(
                text("""
                SELECT * FROM mobile_auth_tokens
                WHERE token_hash = :hash AND expires_at > :now
                """),
                {"hash": token_hash, "now": datetime.now(timezone.utc)},
            )
            row = result.fetchone()
            # ::DEV — sqlite/aiosqlite: açık cursor iken commit yapılırsa
            # "cannot commit transaction - SQL statements in progress" (500)
            # hatası oluşur; satırı okur okumaz cursor'ı kapat.
            result.close()

            if not row:
                return False

            auth = MobileAuthToken(**dict(row._mapping))
            auth.last_used_at = datetime.now(timezone.utc)
            await session.commit()

        return True

    async def revoke_token(self, token: str) -> bool:
        """Revoke a token (logout)."""
        token_hash = self._hash_token(token)

        async with get_session() as session:
            result = await session.execute(
                text("DELETE FROM mobile_auth_tokens WHERE token_hash = :hash"),
                {"hash": token_hash},
            )
            await session.commit()
            return result.rowcount > 0

    async def _record_failed_attempt(self, username: str) -> None:
        async with get_session() as session:
            result = await session.execute(
                text("SELECT * FROM mobile_auth_tokens WHERE username = :user ORDER BY created_at DESC LIMIT 1"),
                {"user": username},
            )
            row = result.fetchone()
            result.close()  # ::DEV — cursor kapanmadan commit SQLITE hatası verir
            if row:
                auth = MobileAuthToken(**dict(row._mapping))
                auth.failed_attempts += 1
                if auth.failed_attempts >= self.config.max_failed_attempts:
                    auth.locked_until = datetime.now(timezone.utc) + timedelta(minutes=self.config.lockout_minutes)
                await session.commit()

    async def _is_locked(self, username: str) -> bool:
        async with get_session() as session:
            result = await session.execute(
                text("SELECT locked_until FROM mobile_auth_tokens WHERE username = :user ORDER BY created_at DESC LIMIT 1"),
                {"user": username},
            )
            row = result.fetchone()
            if row and row.locked_until and row.locked_until > datetime.now(timezone.utc):
                return True
        return False


# Global services
install_bridge_service = InstallBridgeService()
mobile_auth_service = MobileAuthService()