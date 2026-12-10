# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Complete backend implementation with FastAPI
- Mobile app integration (Flutter)
- WebSocket real-time communication
- Paper trading portfolio management
- Technical analysis engine (EMA, RSI, Bollinger, MACD)
- Visual strategy builder with drag-and-drop
- Chart replay for historical practice
- Alarm system (price, indicator, risk)
- Push notifications (FCM)
- Biometric authentication
- Offline cache with Hive
- Deep linking support
- Share functionality
- Home screen widget
- Comprehensive audit logging
- GDPR/KVKK compliance
- Financial regulation compliance (MiFID II, EMIR)
- Prometheus/Grafana monitoring
- Docker deployment
- CI/CD pipeline

## [1.0.0] - 2024-01-15

### Added
- Initial release
- Core backend with FastAPI
- SQLite database with SQLAlchemy
- WebSocket server with sequence tracking
- REST API endpoints (30+)
- Paper trading portfolio
- Technical indicators (EMA, RSI, BB, MACD)
- Walk-forward optimization (DSR, PBO, OOS)
- Experiment/Evidence system
- GO/NO-GO gate
- Install bridge (QR/SMS)
- Mobile authentication
- Deep linking
- Chart service with fl_chart
- Visual strategy builder
- Chart replay
- Alarm system
- FCM push notifications
- Biometric auth
- Offline cache
- Deep links
- Share service
- Home screen widget
- Security module (encryption, API keys, rate limiting, audit)
- Compliance module (GDPR, KVKK, MiFID II, EMIR)
- Prometheus/Grafana monitoring
- Loki log aggregation
- Docker deployment
- Systemd service
- GitHub Actions CI/CD

### Security
- Argon2 password hashing
- Fernet encryption
- HMAC-based CSRF protection
- Rate limiting
- Audit logging
- Input validation
- Security headers
- API key management

### Compliance
- GDPR Article 30 processing register
- Data subject rights (access, rectification, erasure, portability)
- Consent management
- Data retention policies
- Data breach logging
- Financial regulation reporting (MiFID II, EMIR)

## [0.9.0] - 2023-12-01

### Added
- Alpha release for internal testing
- Basic backend structure
- WebSocket protocol
- Initial REST endpoints

## [0.1.0] - 2023-11-01

### Added
- Project initialization
- Basic project structure
- Configuration management
- Database models