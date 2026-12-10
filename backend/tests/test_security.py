# HSC Borsa Analiz - Security Tests
import pytest
import time
from datetime import datetime, timedelta

from app.core.security import (
    hash_password,
    verify_password,
    EncryptionService,
    APIKeyManager,
    APIKey,
    Permission,
    RateLimiter,
    AuditLogger,
    AuditEventType,
    InputValidator,
    CSRFProtection,
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        password = "test_password_123"
        hashed = hash_password(password)
        assert verify_password(password, hashed)
        assert not verify_password("wrong_password", hashed)

    def test_different_hashes(self):
        password = "test_password"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2  # Different salts
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)


class TestEncryptionService:
    def test_encrypt_decrypt(self):
        service = EncryptionService()
        data = "sensitive_data_123"
        encrypted = service.encrypt(data)
        decrypted = service.decrypt(encrypted)
        assert decrypted == data

    def test_encrypt_dict(self):
        service = EncryptionService()
        data = {"key": "value", "number": 123}
        encrypted = service.encrypt_dict(data)
        decrypted = service.decrypt_dict(encrypted)
        assert decrypted == data


class TestAPIKeyManager:
    def setup_method(self):
        self.manager = APIKeyManager()

    def test_create_key(self):
        raw_key, api_key = self.manager.create_key(
            name="Test Key",
            permissions=[Permission.READ, Permission.WRITE],
            rate_limit=100,
        )
        assert raw_key is not None
        assert len(raw_key) > 20
        assert api_key.name == "Test Key"
        assert Permission.READ in api_key.permissions
        assert api_key.rate_limit == 100

    def test_verify_key(self):
        raw_key, api_key = self.manager.create_key(
            name="Test Key",
            permissions=[Permission.READ],
        )
        verified = self.manager.verify_key(raw_key)
        assert verified is not None
        assert verified.id == api_key.id

    def test_verify_invalid_key(self):
        result = self.manager.verify_key("invalid_key")
        assert result is None

    def test_revoke_key(self):
        raw_key, api_key = self.manager.create_key(name="Test Key", permissions=[Permission.READ])
        assert self.manager.revoke_key(api_key.id)
        assert self.manager.verify_key(raw_key) is None

    def test_key_expiration(self):
        raw_key, api_key = self.manager.create_key(
            name="Expiring Key",
            permissions=[Permission.READ],
            expires_in_days=1,
        )
        # Manually set expiration to past
        api_key.expires_at = datetime.utcnow() - timedelta(days=1)
        assert self.manager.verify_key(raw_key) is None


class TestRateLimiter:
    def test_basic_rate_limiting(self):
        limiter = RateLimiter(default_rate=10, default_burst=5)
        key = "test_user"

        # Should allow up to burst
        for i in range(5):
            allowed, remaining = limiter.check_limit(key)
            assert allowed
            assert remaining == 4 - i

        # Should deny after burst
        allowed, remaining = limiter.check_limit(key)
        assert not allowed
        assert remaining == 0

    def test_token_refill(self):
        limiter = RateLimiter(default_rate=10, default_burst=2)
        key = "test_user"

        # Use all tokens
        limiter.check_limit(key)
        limiter.check_limit(key)
        allowed, _ = limiter.check_limit(key)
        assert not allowed

        # Wait for refill
        time.sleep(0.3)
        allowed, remaining = limiter.check_limit(key)
        assert allowed
        assert remaining >= 0

    def test_custom_rate_limit(self):
        limiter = RateLimiter()
        key = "custom_user"

        allowed, remaining = limiter.check_limit(key, rate=5, burst=3)
        assert allowed
        assert remaining == 2


class TestAuditLogger:
    def setup_method(self):
        self.logger = AuditLogger()

    def test_log_event(self):
        self.logger.log(
            event_type=AuditEventType.LOGIN,
            action="user_login",
            result="success",
            user_id="user123",
            ip_address="192.168.1.1",
            details={"method": "password"},
        )
        events = self.logger.get_events(user_id="user123")
        assert len(events) == 1
        assert events[0].event_type == AuditEventType.LOGIN
        assert events[0].result == "success"

    def test_get_events_filtered(self):
        self.logger.log(AuditEventType.LOGIN, "login", "success", user_id="user1")
        self.logger.log(AuditEventType.LOGOUT, "logout", "success", user_id="user1")
        self.logger.log(AuditEventType.LOGIN, "login", "failed", user_id="user2")

        events = self.logger.get_events(user_id="user1")
        assert len(events) == 2

        events = self.logger.get_events(event_type=AuditEventType.LOGIN)
        assert len(events) == 2


class TestInputValidator:
    def test_validate_symbol(self):
        assert InputValidator.validate_symbol("BTCUSDT")
        assert InputValidator.validate_symbol("THYAO")
        assert InputValidator.validate_symbol("AAPL.US")
        assert not InputValidator.validate_symbol("")
        assert not InputValidator.validate_symbol("btcusdt")  # lowercase
        assert not InputValidator.validate_symbol("BTC/USDT")  # invalid char

    def test_validate_price(self):
        assert InputValidator.validate_price(100.50)
        assert InputValidator.validate_price(0.001)
        assert not InputValidator.validate_price(0)
        assert not InputValidator.validate_price(-10)
        assert not InputValidator.validate_price(2_000_000)

    def test_validate_quantity(self):
        assert InputValidator.validate_quantity(1.5)
        assert InputValidator.validate_quantity(1000)
        assert not InputValidator.validate_quantity(0)
        assert not InputValidator.validate_quantity(-1)

    def test_sanitize_string(self):
        assert InputValidator.sanitize_string("hello world") == "hello world"
        assert InputValidator.sanitize_string("hello\x00world") == "helloworld"
        assert len(InputValidator.sanitize_string("a" * 2000, max_length=100)) == 100

    def test_validate_ip(self):
        assert InputValidator.validate_ip_address("192.168.1.1")
        assert InputValidator.validate_ip_address("2001:db8::1")
        assert not InputValidator.validate_ip_address("invalid")
        assert not InputValidator.validate_ip_address("999.999.999.999")


class TestCSRFProtection:
    def test_generate_validate(self):
        csrf = CSRFProtection("test_secret")
        session_id = "session123"
        token = csrf.generate_token(session_id)
        assert len(token) == 32
        assert csrf.validate_token(session_id, token)

    def test_invalid_token(self):
        csrf = CSRFProtection("test_secret")
        assert not csrf.validate_token("session123", "invalid_token")
        assert not csrf.validate_token("session123", "")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])