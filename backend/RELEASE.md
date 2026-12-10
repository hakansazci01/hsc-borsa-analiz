# HSC Borsa Analiz - Release Guide

## Versioning

We follow [Semantic Versioning](https://semver.org/):
- **MAJOR**: Breaking changes
- **MINOR**: New features (backward compatible)
- **PATCH**: Bug fixes (backward compatible)

## Release Process

### 1. Prepare Release

```bash
# Ensure all tests pass
pytest tests/ -v

# Check code quality
black --check app/
isort --check-only app/
mypy app/
ruff check app/

# Update version in config.yaml
# version: "1.2.0"
```

### 2. Create Release Branch

```bash
git checkout -b release/v1.2.0
git push origin release/v1.2.0
```

### 3. GitHub Actions Pipeline

The CI/CD pipeline will:
1. Run linting and type checks
2. Run unit tests (with coverage)
3. Run integration tests
4. Run security scans (Trivy, Bandit)
5. Build and push Docker image
5. Deploy to staging (develop branch)
6. Deploy to production (release tag)

### 4. Create Release Tag

```bash
git tag -a v1.2.0 -m "Release v1.2.0"
git push origin v1.2.0
```

### 5. GitHub Release

Create a GitHub release with:
- Tag: `v1.2.0`
- Title: `Release v1.2.0`
- Description: Changelog
- Assets: Docker image, SBOM

## Changelog Format

```markdown
## [1.2.0] - 2024-01-15

### Added
- New feature X
- New endpoint Y

### Changed
- Improved performance of Z
- Updated dependency A to v2.0

### Fixed
- Bug in module B
- Memory leak in service C

### Security
- Updated dependency D to patch vulnerability
```

## Docker Images

Images are published to GitHub Container Registry:
- `ghcr.io/username/hsc-borsa:v1.2.0`
- `ghcr.io/username/hsc-borsa:latest`

## Rollback Procedure

```bash
# Rollback to previous version
docker pull ghcr.io/username/hsc-borsa:v1.1.0
docker-compose down
docker-compose up -d
```

## Environment Variables

Required for production:
- `TWELVE_DATA_API_KEY`
- `ALPHAVANTAGE_API_KEY`
- `MOBILE_AUTH_USERNAME`
- `MOBILE_AUTH_PASSWORD`
- `SMTP_PASSWORD` (for alerts)
- `SLACK_WEBHOOK_URL` (for notifications)
- `GRAFANA_PASSWORD`

## Health Checks

```bash
# API health
curl http://localhost:8010/health

# Metrics
curl http://localhost:8010/metrics

# Docker health
docker ps --filter "name=hsc-api"
```

## Database Migrations

```bash
# Run migrations
python -m alembic upgrade head

# Create migration
python -m alembic revision --autogenerate -m "Description"
```

## Monitoring

- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin)
- **Alertmanager**: http://localhost:9093
- **Loki**: http://localhost:3100

## Backup

```bash
# Database backup
docker exec hsc-api sqlite3 /app/data/hsc.db .dump > backup_$(date +%Y%m%d).sql

# Restore
docker exec -i hsc-api sqlite3 /app/data/hsc.db < backup_20240115.sql
```

## Support

- **Issues**: GitHub Issues
- **Security**: security@hsc-borsa.example.com
- **Documentation**: /docs