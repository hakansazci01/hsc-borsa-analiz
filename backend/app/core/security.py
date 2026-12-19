# HSC Borsa Analiz - Security Module
# Encryption, authentication, rate limiting, audit logging
import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization
from passlib.context import CryptContext
from passlib.hash import argon2

from app.core.config import settings


class Permission(str, Enum):
    """System permissions"""
    READ = "read"
    WRITE = "write"
    ADMIN = "admin"
    MOBILE_ACCESS = "mobile_access"
    STRATEGY_CREATE = "strategy_create"
    STRATEGY_EXECUTE = "strategy_execute"
    ALARM_MANAGE = "alarm_manage"
    EXPERIMENT_MANAGE = "experiment_manage"
    SYSTEM_CONFIG = "system_config"


class Role(str, Enum):
    """User roles"""
    VIEWER = "viewer"
    TRADER = "trader"
    ADMIN = "admin"
    SYSTEM = "system"


# Role-Permission mapping
ROLE_PERMISSIONS: Dict[Role, List[Permission]] = {
    Role.VIEWER: [Permission.READ, Permission.MOBILE_ACCESS],
    Role.TRADER: [Permission.READ, Permission.WRITE, Permission.MOBILE_ACCESS, Permission.STRATEGY_CREATE, Permission.ALARM_MANAGE],
    Role.ADMIN: list(Permission),
    Role.SYSTEM: list(Permission),
}


# Password hashing
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using Argon2"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)


# Encryption
class EncryptionService:
    """Handles encryption/decryption of sensitive data"""

    def __init__(self, key: Optional[bytes] = None):
        if key is None:
            # Derive key from settings
            master_key = getattr(settings, "ENCRYPTION_MASTER_KEY", "").encode()
            if not master_key:
                master_key = secrets.token_bytes(32)
            self._fernet = Fernet(Fernet.generate_key())
        else:
            self._fernet = Fernet(key)

    def encrypt(self, data: str) -> str:
        """Encrypt string data"""
        return self._fernet.encrypt(data.encode()).decode()

    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt string data"""
        return self._fernet.decrypt(encrypted_data.encode()).decode()

    def encrypt_dict(self, data: Dict[str, Any]) -> str:
        """Encrypt dictionary as JSON"""
        import json
        return self.encrypt(json.dumps(data))

    def decrypt_dict(self, encrypted_data: str) -> Dict[str, Any]:
        """Decrypt to dictionary"""
        import json
        return json.loads(self.decrypt(encrypted_data))


# API Key management
@dataclass
class APIKey:
    """API Key model"""
    id: str
    name: str
    key_hash: str
    key_prefix: str  # First 8 chars for identification
    permissions: List[Permission]
    rate_limit: int  # requests per minute
    created_at: datetime
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    is_active: bool = True

    def check_permission(self, permission: Permission) -> bool:
        return permission in self.permissions

    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at


class APIKeyManager:
    """Manages API keys"""

    def __init__(self):
        self._keys: Dict[str, APIKey] = {}
        self._prefix_index: Dict[str, str] = {}  # prefix -> key_id

    def create_key(
        self,
        name: str,
        permissions: List[Permission],
        rate_limit: int = 60,
        expires_in_days: Optional[int] = None,
    ) -> tuple[str, APIKey]:
        """Create a new API key. Returns (raw_key, api_key_object)"""
        raw_key = secrets.token_urlsafe(32)
        key_hash = self._hash_key(raw_key)
        key_prefix = raw_key[:8]

        expires_at = None
        if expires_in_days:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        api_key = APIKey(
            id=secrets.token_urlsafe(16),
            name=name,
            key_hash=key_hash,
            key_prefix=key_prefix,
            permissions=permissions,
            rate_limit=rate_limit,
            created_at=datetime.now(timezone.utc),
            expires_at=expires_at,
        )

        self._keys[api_key.id] = api_key
        self._prefix_index[key_prefix] = api_key.id

        return raw_key, api_key

    def verify_key(self, raw_key: str) -> Optional[APIKey]:
        """Verify an API key and return the key object if valid"""
        key_hash = self._hash_key(raw_key)
        key_prefix = raw_key[:8]

        # Fast lookup by prefix
        key_id = self._prefix_index.get(key_prefix)
        if not key_id:
            return None

        api_key = self._keys.get(key_id)
        if not api_key or not api_key.is_active:
            return None

        if not hmac.compare_digest(api_key.key_hash, key_hash):
            return None

        if api_key.is_expired():
            return None

        # Update last used
        api_key.last_used_at = datetime.now(timezone.utc)
        return api_key

    def revoke_key(self, key_id: str) -> bool:
        """Revoke an API key"""
        if key_id in self._keys:
            key = self._keys[key_id]
            key.is_active = False
            self._prefix_index.pop(key.key_prefix, None)
            return True
        return False

    def get_key(self, key_id: str) -> Optional[APIKey]:
        return self._keys.get(key_id)

    def list_keys(self, include_revoked: bool = False) -> List[APIKey]:
        keys = list(self._keys.values())
        if not include_revoked:
            keys = [k for k in keys if k.is_active]
        return keys

    def _hash_key(self, key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()


# Rate Limiter
class RateLimiter:
    """Token bucket rate limiter"""

    def __init__(self, default_rate: int = 60, default_burst: int = 10):
        self.default_rate = default_rate
        self.default_burst = default_burst
        self._buckets: Dict[str, Dict[str, Any]] = {}

    def _get_bucket(self, key: str, rate: int, burst: int) -> Dict[str, Any]:
        if key not in self._buckets:
            self._buckets[key] = {
                "tokens": burst,
                "last_refill": time.time(),
                "rate": rate,
                "burst": burst,
            }
        return self._buckets[key]

    def _refill(self, bucket: Dict[str, Any]) -> None:
        now = time.time()
        elapsed = now - bucket["last_refill"]
        new_tokens = elapsed * bucket["rate"]
        bucket["tokens"] = min(bucket["burst"], bucket["tokens"] + new_tokens)
        bucket["last_refill"] = now

    def check_limit(self, key: str, rate: Optional[int] = None, burst: Optional[int] = None) -> tuple[bool, int]:
        """Check if request is allowed. Returns (allowed, remaining_tokens)"""
        rate = rate or self.default_rate
        burst = burst or self.default_burst
        bucket = self._get_bucket(key, rate, burst)

        self._refill(bucket)

        if bucket["tokens"] >= 1:
            bucket["tokens"] -= 1
            return True, int(bucket["tokens"])
        return False, 0

    def get_remaining(self, key: str) -> int:
        bucket = self._buckets.get(key)
        if not bucket:
            return self.default_burst
        self._refill(bucket)
        return int(bucket["tokens"])

    def reset(self, key: str) -> None:
        self._buckets.pop(key, None)


# Audit Logger
class AuditEventType(str, Enum):
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"
    PERMISSION_CHANGED = "permission_changed"
    CONFIG_CHANGED = "config_changed"
    STRATEGY_CREATED = "strategy_created"
    STRATEGY_EXECUTED = "strategy_executed"
    ALARM_TRIGGERED = "alarm_triggered"
    EXPERIMENT_SUBMITTED = "experiment_submitted"
    DATA_EXPORTED = "data_exported"
    SECURITY_VIOLATION = "security_violation"


@dataclass
class AuditEvent:
    event_type: AuditEventType
    user_id: Optional[str]
    ip_address: Optional[str]
    user_agent: Optional[str]
    resource: Optional[str]
    action: str
    result: str  # success, failure, error
    details: Dict[str, Any]
    timestamp: datetime
    severity: str = "info"  # info, warning, critical


class AuditLogger:
    """Security audit logger"""

    def __init__(self):
        self._events: List[AuditEvent] = []
        self._max_events = 100000

    def log(
        self,
        event_type: AuditEventType,
        action: str,
        result: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        severity: str = "info",
    ) -> None:
        event = AuditEvent(
            event_type=event_type,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            resource=resource,
            action=action,
            result=result,
            details=details or {},
            timestamp=datetime.now(timezone.utc),
            severity=severity,
        )

        self._events.append(event)

        # Trim old events
        if len(self._events) > self._max_events:
            self._events = self._events[-self._max_events:]

        # Also log to standard logger
        import logging
        logger = logging.getLogger("audit")
        logger.log(
            logging.INFO if severity == "info" else logging.WARNING if severity == "warning" else logging.ERROR,
            f"AUDIT: {event_type.value} | user={user_id} | ip={ip_address} | action={action} | result={result} | details={details}",
        )

    def get_events(
        self,
        user_id: Optional[str] = None,
        event_type: Optional[AuditEventType] = None,
        since: Optional[datetime] = None,
        limit: int = 1000,
    ) -> List[AuditEvent]:
        events = self._events

        if user_id:
            events = [e for e in events if e.user_id == user_id]
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if since:
            events = [e for e in events if e.timestamp >= since]

        return events[-limit:]

    def get_security_events(self, since: Optional[datetime] = None) -> List[AuditEvent]:
        """Get security-related events"""
        security_types = {
            AuditEventType.LOGIN_FAILED,
            AuditEventType.SECURITY_VIOLATION,
            AuditEventType.PERMISSION_CHANGED,
        }
        events = [e for e in self._events if e.event_type in security_types]
        if since:
            events = [e for e in events if e.timestamp >= since]
        return events


# Input Validation
class InputValidator:
    """Validates and sanitizes input"""

    @staticmethod
    def validate_symbol(symbol: str) -> bool:
        """Validate trading symbol format (must be uppercase)"""
        if not symbol or len(symbol) > 20:
            return False
        # Allow alphanumeric, dots, dashes, underscores - must be uppercase
        import re
        return bool(re.match(r'^[A-Z0-9._-]+$', symbol))

    @staticmethod
    def validate_price(price: float) -> bool:
        """Validate price is reasonable"""
        return 0 < price < 1_000_000

    @staticmethod
    def validate_quantity(qty: float) -> bool:
        """Validate quantity"""
        return 0 < qty < 1_000_000_000

    @staticmethod
    def sanitize_string(value: str, max_length: int = 1000) -> str:
        """Sanitize string input"""
        if not value:
            return ""
        # Remove control characters
        cleaned = ''.join(char for char in value if ord(char) >= 32 or char in '\n\r\t')
        return cleaned[:max_length]

    @staticmethod
    def validate_json_size(data: dict, max_size_kb: int = 100) -> bool:
        """Validate JSON payload size"""
        import json
        size = len(json.dumps(data).encode('utf-8'))
        return size <= max_size_kb * 1024

    @staticmethod
    def validate_ip_address(ip: str) -> bool:
        """Validate IP address format"""
        import ipaddress
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False


# CSRF Protection
class CSRFProtection:
    """CSRF token management"""

    def __init__(self, secret: str, token_length: int = 32):
        self.secret = secret.encode()
        self.token_length = token_length
        self._tokens: Dict[str, tuple[str, float]] = {}  # session_id -> (token, timestamp)

    def generate_token(self, session_id: str) -> str:
        """Generate CSRF token for session"""
        message = f"{session_id}:{time.time()}".encode()
        token = hmac.new(self.secret, message, hashlib.sha256).hexdigest()[:self.token_length]
        self._tokens[session_id] = (token, time.time())
        return token

    def validate_token(self, session_id: str, token: str, max_age: int = 3600) -> bool:
        """Validate CSRF token"""
        if not token or len(token) != self.token_length:
            return False

        # Check if token exists and is not expired
        stored = self._tokens.get(session_id)
        if not stored:
            return False

        stored_token, timestamp = stored
        if time.time() - timestamp > max_age:
            return False

        return hmac.compare_digest(token, stored_token)


# Security Headers
SECURITY_HEADERS = {
    "X-Frame-Options": "SAMEORIGIN",
    "X-Content-Type-Options": "nosniff",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' wss: https:; frame-ancestors 'self';",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}


# Audit Event Types
class AuditEventType(str, Enum):
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"
    PERMISSION_CHANGED = "permission_changed"
    CONFIG_CHANGED = "config_changed"
    STRATEGY_CREATED = "strategy_created"
    STRATEGY_EXECUTED = "strategy_executed"
    ALARM_TRIGGERED = "alarm_triggered"
    EXPERIMENT_SUBMITTED = "experiment_submitted"
    DATA_EXPORTED = "data_exported"
    SECURITY_VIOLATION = "security_violation"


# Global instances
encryption_service = EncryptionService()
api_key_manager = APIKeyManager()
rate_limiter = RateLimiter()
audit_logger = AuditLogger()
input_validator = InputValidator()
csrf_protection = CSRFProtection(getattr(settings, "CSRF_SECRET", secrets.token_urlsafe(32)))