# HSC Borsa Analiz - Compliance & Data Protection
# GDPR, KVKK, Financial regulations compliance
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import json
import hashlib
import secrets

from app.core.config import settings
from app.core.security import audit_logger, AuditEventType, encryption_service


class DataCategory(str, Enum):
    """Categories of personal data"""
    IDENTITY = "identity"           # Name, email, phone
    AUTHENTICATION = "auth"         # Passwords, tokens, API keys
    FINANCIAL = "financial"         # Portfolio, trades, balances
    TRADING = "trading"             # Strategies, signals, decisions
    LOCATION = "location"           # IP address, geolocation
    TECHNICAL = "technical"         # Device info, user agent
    AUDIT = "audit"                 # Audit logs, security events


class LawfulBasis(str, Enum):
    """GDPR Article 6 lawful bases"""
    CONSENT = "consent"
    CONTRACT = "contract"
    LEGAL_OBLIGATION = "legal_obligation"
    VITAL_INTERESTS = "vital_interests"
    PUBLIC_TASK = "public_task"
    LEGITIMATE_INTERESTS = "legitimate_interests"


class RetentionPolicy:
    """Data retention policies per category"""

    POLICIES = {
        DataCategory.IDENTITY: timedelta(days=2555),      # 7 years (financial regulation)
        DataCategory.AUTHENTICATION: timedelta(days=365),  # 1 year after last login
        DataCategory.FINANCIAL: timedelta(days=2555),      # 7 years (tax/audit)
        DataCategory.TRADING: timedelta(days=2555),        # 7 years (financial regulation)
        DataCategory.LOCATION: timedelta(days=90),         # 90 days (security)
        DataCategory.TECHNICAL: timedelta(days=30),        # 30 days (debugging)
        DataCategory.AUDIT: timedelta(days=2555),          # 7 years (compliance)
    }

    @classmethod
    def get_retention_period(cls, category: DataCategory) -> timedelta:
        return cls.POLICIES.get(category, timedelta(days=365))

    @classmethod
    def is_expired(cls, category: DataCategory, created_at: datetime) -> bool:
        retention = cls.get_retention_period(category)
        return datetime.now(timezone.utc) - created_at > retention


@dataclass
class DataProcessingRecord:
    """GDPR Article 30 record of processing activities"""
    id: str
    category: DataCategory
    purpose: str
    lawful_basis: LawfulBasis
    data_subjects: List[str]
    data_types: List[str]
    recipients: List[str]
    retention_period: timedelta
    security_measures: List[str]
    created_at: datetime
    updated_at: datetime
    dpo_approved: bool = False


@dataclass
class DataSubjectRequest:
    """GDPR Data Subject Rights request"""
    id: str
    request_type: str  # access, rectification, erasure, portability, restriction, objection
    subject_identifier: str
    status: str  # pending, processing, completed, rejected
    requested_at: datetime
    completed_at: Optional[datetime]
    details: Dict[str, Any]
    verified: bool = False


class ComplianceManager:
    """Manages compliance with GDPR, KVKK, and financial regulations"""

    def __init__(self):
        self.processing_records: Dict[str, DataProcessingRecord] = {}
        self.subject_requests: Dict[str, DataSubjectRequest] = {}
        self.consent_records: Dict[str, Dict[str, Any]] = {}
        self.data_breach_log: List[Dict[str, Any]] = []

        # Initialize default processing records
        self._init_default_records()

    def _init_default_records(self) -> None:
        """Initialize default processing records for the application"""

        # User authentication data
        self.register_processing(
            category=DataCategory.AUTHENTICATION,
            purpose="User authentication and session management",
            lawful_basis=LawfulBasis.CONTRACT,
            data_subjects=["registered_users"],
            data_types=["email", "password_hash", "api_keys", "session_tokens"],
            recipients=["system"],
            security_measures=["argon2_hashing", "encryption_at_rest", "tls_in_transit", "rate_limiting"],
        )

        # Trading data
        self.register_processing(
            category=DataCategory.TRADING,
            purpose="Paper trading simulation and strategy testing",
            lawful_basis=LawfulBasis.CONSENT,
            data_subjects=["registered_users"],
            data_types=["strategies", "signals", "decisions", "portfolio_positions", "paper_trades"],
            recipients=["system", "user"],
            security_measures=["encryption_at_rest", "access_control", "audit_logging"],
        )

        # Financial data
        self.register_processing(
            category=DataCategory.FINANCIAL,
            purpose="Portfolio tracking and performance analysis",
            lawful_basis=LawfulBasis.LEGITIMATE_INTERESTS,
            data_subjects=["registered_users"],
            data_types=["portfolio_values", "pnl", "risk_metrics", "performance_history"],
            recipients=["system", "user"],
            security_measures=["encryption_at_rest", "access_control", "audit_logging"],
        )

        # Audit & Security
        self.register_processing(
            category=DataCategory.AUDIT,
            purpose="Security monitoring and compliance auditing",
            lawful_basis=LawfulBasis.LEGAL_OBLIGATION,
            data_subjects=["all_users"],
            data_types=["login_attempts", "api_access", "config_changes", "security_events"],
            recipients=["system", "compliance_team"],
            security_measures=["immutable_logs", "encryption", "access_control", "retention_policy"],
        )

        # Technical data
        self.register_processing(
            category=DataCategory.TECHNICAL,
            purpose="Service operation and debugging",
            lawful_basis=LawfulBasis.LEGITIMATE_INTERESTS,
            data_subjects=["all_users"],
            data_types=["ip_address", "user_agent", "device_info", "connection_logs"],
            recipients=["system"],
            security_measures=["anonymization_after_30_days", "encryption_in_transit"],
        )

    def register_processing(
        self,
        category: DataCategory,
        purpose: str,
        lawful_basis: LawfulBasis,
        data_subjects: List[str],
        data_types: List[str],
        recipients: List[str],
        security_measures: List[str],
    ) -> DataProcessingRecord:
        """Register a new processing activity"""
        record = DataProcessingRecord(
            id=secrets.token_urlsafe(16),
            category=category,
            purpose=purpose,
            lawful_basis=lawful_basis,
            data_subjects=data_subjects,
            data_types=data_types,
            recipients=recipients,
            retention_period=RetentionPolicy.get_retention_period(category),
            security_measures=security_measures,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.processing_records[record.id] = record
        return record

    def get_processing_records(self, category: Optional[DataCategory] = None) -> List[DataProcessingRecord]:
        records = list(self.processing_records.values())
        if category:
            records = [r for r in records if r.category == category]
        return records

    def update_record(self, record_id: str, **kwargs) -> bool:
        if record_id not in self.processing_records:
            return False
        record = self.processing_records[record_id]
        for key, value in kwargs.items():
            if hasattr(record, key):
                setattr(record, key, value)
        record.updated_at = datetime.now(timezone.utc)
        return True

    # Consent Management
    def record_consent(
        self,
        user_id: str,
        purpose: str,
        granted: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        """Record user consent"""
        consent_id = secrets.token_urlsafe(16)
        self.consent_records[consent_id] = {
            "user_id": user_id,
            "purpose": purpose,
            "granted": granted,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ip_address": ip_address,
            "user_agent": user_agent,
            "version": "1.0",
        }

    def withdraw_consent(self, user_id: str, purpose: str) -> bool:
        """Withdraw user consent"""
        for consent_id, consent in self.consent_records.items():
            if consent["user_id"] == user_id and consent["purpose"] == purpose and consent["granted"]:
                consent["granted"] = False
                consent["withdrawn_at"] = datetime.now(timezone.utc).isoformat()
                return True
        return False

    def check_consent(self, user_id: str, purpose: str) -> bool:
        """Check if user has granted consent for purpose"""
        for consent in self.consent_records.values():
            if consent["user_id"] == user_id and consent["purpose"] == purpose:
                return consent["granted"]
        return False

    # Data Subject Rights
    def submit_subject_request(
        self,
        request_type: str,
        subject_identifier: str,
        details: Dict[str, Any],
    ) -> DataSubjectRequest:
        """Submit a data subject rights request"""
        request = DataSubjectRequest(
            id=secrets.token_urlsafe(16),
            request_type=request_type,
            subject_identifier=subject_identifier,
            status="pending",
            requested_at=datetime.now(timezone.utc),
            completed_at=None,
            details=details,
        )
        self.subject_requests[request.id] = request
        return request

    def process_subject_request(self, request_id: str, action: str, admin_id: str) -> bool:
        """Process a data subject request"""
        if request_id not in self.subject_requests:
            return False

        request = self.subject_requests[request_id]
        if action == "approve":
            request.status = "processing"
        elif action == "complete":
            request.status = "completed"
            request.completed_at = datetime.now(timezone.utc)
        elif action == "reject":
            request.status = "rejected"
            request.completed_at = datetime.now(timezone.utc)

        return True

    def get_subject_requests(self, status: Optional[str] = None) -> List[DataSubjectRequest]:
        requests = list(self.subject_requests.values())
        if status:
            requests = [r for r in requests if r.status == status]
        return requests

    # Data Retention & Cleanup
    def cleanup_expired_data(self) -> Dict[str, int]:
        """Clean up data past retention period"""
        cleaned = {}

        # This would integrate with actual data stores
        # For now, return counts
        for category in DataCategory:
            cleaned[category.value] = 0  # Would be actual count

        return cleaned

    def get_retention_report(self) -> Dict[str, Any]:
        """Generate data retention report"""
        report = {}
        for category in DataCategory:
            period = RetentionPolicy.get_retention_period(category)
            report[category.value] = {
                "retention_days": period.days,
                "description": f"Data retained for {period.days} days",
            }
        return report

    # Data Breach Management
    def log_data_breach(
        self,
        description: str,
        affected_categories: List[DataCategory],
        estimated_subjects: int,
        risk_level: str,  # low, medium, high, critical
        discovered_at: datetime,
        reported_to_authority: bool = False,
        reported_to_subjects: bool = False,
    ) -> str:
        """Log a data breach incident"""
        breach_id = secrets.token_urlsafe(16)
        breach = {
            "id": breach_id,
            "description": description,
            "affected_categories": [c.value for c in affected_categories],
            "estimated_subjects": estimated_subjects,
            "risk_level": risk_level,
            "discovered_at": discovered_at.isoformat(),
            "reported_to_authority": reported_to_authority,
            "reported_to_subjects": reported_to_subjects,
            "status": "open",
        }
        self.data_breach_log.append(breach)

        # Log to audit
        audit_logger.log(
            event_type=AuditEventType.SECURITY_VIOLATION,
            action="data_breach_logged",
            result="logged",
            severity="critical",
            details=breach,
        )

        return breach_id

    def get_breach_log(self) -> List[Dict[str, Any]]:
        return self.data_breach_log

    # Compliance Reports
    def generate_compliance_report(self) -> Dict[str, Any]:
        """Generate comprehensive compliance report"""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "processing_activities": len(self.processing_records),
            "active_consents": sum(1 for c in self.consent_records.values() if c["granted"]),
            "pending_subject_requests": len([r for r in self.subject_requests.values() if r.status == "pending"]),
            "open_breaches": len([b for b in self.data_breach_log if b["status"] == "open"]),
            "retention_policies": self.get_retention_report(),
            "categories_covered": [c.value for c in DataCategory],
        }

    def export_processing_register(self) -> str:
        """Export Article 30 register as JSON"""
        data = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "records": [
                {
                    "id": r.id,
                    "category": r.category.value,
                    "purpose": r.purpose,
                    "lawful_basis": r.lawful_basis.value,
                    "data_subjects": r.data_subjects,
                    "data_types": r.data_types,
                    "recipients": r.recipients,
                    "retention_days": r.retention_period.days,
                    "security_measures": r.security_measures,
                    "created_at": r.created_at.isoformat(),
                    "updated_at": r.updated_at.isoformat(),
                    "dpo_approved": r.dpo_approved,
                }
                for r in self.processing_records.values()
            ],
        }
        return json.dumps(data, indent=2, ensure_ascii=False)


# Financial Regulation Compliance
class FinancialCompliance:
    """Compliance with financial regulations (MiFID II, EMIR, local regulations)"""

    def __init__(self):
        self.transaction_reports: List[Dict[str, Any]] = []
        self.position_reports: List[Dict[str, Any]] = []

    def report_transaction(
        self,
        user_id: str,
        symbol: str,
        side: str,  # buy, sell
        quantity: float,
        price: float,
        venue: str,
        timestamp: datetime,
        order_type: str = "market",
        strategy_id: Optional[str] = None,
    ) -> str:
        """Report a transaction for regulatory reporting"""
        report_id = secrets.token_urlsafe(16)
        report = {
            "id": report_id,
            "user_id": user_id,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "price": price,
            "notional": quantity * price,
            "venue": venue,
            "timestamp": timestamp.isoformat(),
            "order_type": order_type,
            "strategy_id": strategy_id,
            "reporting_obligation": "MiFID II / Local",
        }
        self.transaction_reports.append(report)
        return report_id

    def report_position(
        self,
        user_id: str,
        symbol: str,
        quantity: float,
        market_value: float,
        currency: str,
        timestamp: datetime,
    ) -> str:
        """Report a position for regulatory reporting"""
        report_id = secrets.token_urlsafe(16)
        report = {
            "id": report_id,
            "user_id": user_id,
            "symbol": symbol,
            "quantity": quantity,
            "market_value": market_value,
            "currency": currency,
            "timestamp": timestamp.isoformat(),
            "reporting_obligation": "EMIR / Local",
        }
        self.position_reports.append(report)
        return report_id

    def get_transaction_report(self, user_id: Optional[str] = None, since: Optional[datetime] = None) -> List[Dict[str, Any]]:
        reports = self.transaction_reports
        if user_id:
            reports = [r for r in reports if r["user_id"] == user_id]
        if since:
            reports = [r for r in reports if datetime.fromisoformat(r["timestamp"]) >= since]
        return reports

    def get_position_report(self, user_id: Optional[str] = None, since: Optional[datetime] = None) -> List[Dict[str, Any]]:
        reports = self.position_reports
        if user_id:
            reports = [r for r in reports if r["user_id"] == user_id]
        if since:
            reports = [r for r in reports if datetime.fromisoformat(r["timestamp"]) >= since]
        return reports

    def generate_regulatory_report(self, report_type: str, period_start: datetime, period_end: datetime) -> Dict[str, Any]:
        """Generate regulatory report for given period"""
        if report_type == "transaction":
            relevant = [r for r in self.transaction_reports
                       if period_start <= datetime.fromisoformat(r["timestamp"]) <= period_end]
            return {
                "type": "transaction_report",
                "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
                "count": len(relevant),
                "total_notional": sum(r["notional"] for r in relevant),
                "by_symbol": {},
                "by_venue": {},
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        elif report_type == "position":
            relevant = [r for r in self.position_reports
                       if period_start <= datetime.fromisoformat(r["timestamp"]) <= period_end]
            return {
                "type": "position_report",
                "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
                "count": len(relevant),
                "total_value": sum(r["market_value"] for r in relevant),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        return {}


# Global instances
compliance_manager = ComplianceManager()
financial_compliance = FinancialCompliance()