# HSC Borsa Analiz - Compliance Tests
import pytest
from datetime import datetime, timedelta

from app.core.compliance import (
    ComplianceManager,
    FinancialCompliance,
    DataCategory,
    LawfulBasis,
    RetentionPolicy,
    DataProcessingRecord,
    DataSubjectRequest,
)


class TestRetentionPolicy:
    def test_retention_periods(self):
        assert RetentionPolicy.get_retention_period(DataCategory.IDENTITY) == timedelta(days=2555)
        assert RetentionPolicy.get_retention_period(DataCategory.AUTHENTICATION) == timedelta(days=365)
        assert RetentionPolicy.get_retention_period(DataCategory.FINANCIAL) == timedelta(days=2555)
        assert RetentionPolicy.get_retention_period(DataCategory.TRADING) == timedelta(days=2555)
        assert RetentionPolicy.get_retention_period(DataCategory.LOCATION) == timedelta(days=90)
        assert RetentionPolicy.get_retention_period(DataCategory.TECHNICAL) == timedelta(days=30)
        assert RetentionPolicy.get_retention_period(DataCategory.AUDIT) == timedelta(days=2555)

    def test_is_expired(self):
        old_date = datetime.utcnow() - timedelta(days=4000)
        recent_date = datetime.utcnow() - timedelta(days=50)  # 50 days is less than 90 days for LOCATION

        assert RetentionPolicy.is_expired(DataCategory.IDENTITY, old_date)
        assert not RetentionPolicy.is_expired(DataCategory.IDENTITY, recent_date)
        assert RetentionPolicy.is_expired(DataCategory.LOCATION, datetime.utcnow() - timedelta(days=100))
        assert not RetentionPolicy.is_expired(DataCategory.LOCATION, recent_date)


class TestComplianceManager:
    def setup_method(self):
        self.manager = ComplianceManager()

    def test_default_records_created(self):
        records = self.manager.get_processing_records()
        assert len(records) >= 5  # Default records

        categories = {r.category for r in records}
        assert DataCategory.AUTHENTICATION in categories
        assert DataCategory.TRADING in categories
        assert DataCategory.FINANCIAL in categories
        assert DataCategory.AUDIT in categories
        assert DataCategory.TECHNICAL in categories

    def test_register_processing(self):
        record = self.manager.register_processing(
            category=DataCategory.TRADING,
            purpose="Custom trading analysis",
            lawful_basis=LawfulBasis.CONSENT,
            data_subjects=["premium_users"],
            data_types=["custom_signals", "backtest_results"],
            recipients=["system"],
            security_measures=["encryption", "access_control"],
        )
        assert record.category == DataCategory.TRADING
        assert record.purpose == "Custom trading analysis"
        assert record.lawful_basis == LawfulBasis.CONSENT

    def test_consent_management(self):
        user_id = "user123"
        purpose = "marketing_emails"

        # Grant consent
        self.manager.record_consent(user_id, purpose, granted=True, ip_address="192.168.1.1")
        assert self.manager.check_consent(user_id, purpose)

        # Withdraw consent
        assert self.manager.withdraw_consent(user_id, purpose)
        assert not self.manager.check_consent(user_id, purpose)

    def test_subject_request(self):
        request = self.manager.submit_subject_request(
            request_type="access",
            subject_identifier="user123",
            details={"scope": "all_data"},
        )
        assert request.request_type == "access"
        assert request.subject_identifier == "user123"
        assert request.status == "pending"

        # Process request
        assert self.manager.process_subject_request(request.id, "approve", "admin1")
        request = self.manager.subject_requests[request.id]
        assert request.status == "processing"

        assert self.manager.process_subject_request(request.id, "complete", "admin1")
        request = self.manager.subject_requests[request.id]
        assert request.status == "completed"
        assert request.completed_at is not None

    def test_data_breach_logging(self):
        breach_id = self.manager.log_data_breach(
            description="Unauthorized access to user database",
            affected_categories=[DataCategory.IDENTITY, DataCategory.AUTHENTICATION],
            estimated_subjects=1000,
            risk_level="high",
            discovered_at=datetime.utcnow(),
        )
        assert breach_id is not None
        breaches = self.manager.get_breach_log()
        assert len(breaches) == 1
        assert breaches[0]["risk_level"] == "high"

    def test_compliance_report(self):
        report = self.manager.generate_compliance_report()
        assert "processing_activities" in report
        assert "retention_policies" in report
        assert "categories_covered" in report


class TestFinancialCompliance:
    def setup_method(self):
        self.compliance = FinancialCompliance()

    def test_transaction_report(self):
        report_id = self.compliance.report_transaction(
            user_id="user123",
            symbol="BTCUSDT",
            side="buy",
            quantity=1.5,
            price=50000,
            venue="Binance",
            timestamp=datetime.utcnow(),
            order_type="market",
            strategy_id="strat_123",
        )
        assert report_id is not None
        reports = self.compliance.get_transaction_report(user_id="user123")
        assert len(reports) == 1
        assert reports[0]["symbol"] == "BTCUSDT"
        assert reports[0]["notional"] == 75000

    def test_position_report(self):
        report_id = self.compliance.report_position(
            user_id="user123",
            symbol="BTCUSDT",
            quantity=1.5,
            market_value=75000,
            currency="USDT",
            timestamp=datetime.utcnow(),
        )
        assert report_id is not None
        reports = self.compliance.get_position_report(user_id="user123")
        assert len(reports) == 1

    def test_regulatory_report(self):
        # Add some test data
        self.compliance.report_transaction("user1", "BTCUSDT", "buy", 1, 50000, "Binance", datetime.utcnow() - timedelta(days=1), "market")
        self.compliance.report_transaction("user2", "ETHUSDT", "sell", 10, 3000, "Binance", datetime.utcnow() - timedelta(days=2), "limit")

        report = self.compliance.generate_regulatory_report(
            "transaction",
            datetime.utcnow() - timedelta(days=7),
            datetime.utcnow(),
        )
        assert report["type"] == "transaction_report"
        assert report["count"] == 2
        assert report["total_notional"] == 80000


if __name__ == "__main__":
    pytest.main([__file__, "-v"])