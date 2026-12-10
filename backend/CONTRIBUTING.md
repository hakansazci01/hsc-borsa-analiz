# Contributing to HSC Borsa Analiz

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## Code of Conduct

By participating, you agree to abide by our Code of Conduct:
- Be respectful and inclusive
- Welcome newcomers
- Focus on constructive feedback
- No harassment or discrimination

## Development Setup

### Prerequisites
- Python 3.12+
- Docker & Docker Compose
- Git

### Local Development

```bash
# Clone repository
git clone https://github.com/username/hsc-borsa-analiz.git
cd hsc-borsa-analiz/backend

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -e ".[dev]"

# Copy config
cp config.local.yaml.example config.local.yaml
# Edit config.local.yaml with your API keys

# Initialize database
python scripts/init_db.py

# Run tests
pytest tests/ -v

# Start development server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8010
```

### Docker Development

```bash
# Start all services
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose -f docker-compose.dev.yml logs -f hsc-api

# Run tests in container
docker-compose -f docker-compose.dev.yml exec hsc-api pytest tests/ -v
```

## Code Style

### Python
- **Formatter**: Black (line length 100)
- **Import sorter**: isort (profile: black)
- **Type checker**: mypy (strict mode)
- **Linter**: ruff

Run all checks:
```bash
black app/
isort app/
mypy app/
ruff check app/
```

### Commit Messages
Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add new chart replay feature
fix: resolve memory leak in chart service
docs: update API documentation
refactor: simplify strategy builder logic
test: add tests for alarm service
chore: update dependencies
```

### Branching Strategy
- `main`: Production-ready code
- `develop`: Integration branch
- `feature/*`: New features
- `fix/*`: Bug fixes
- `release/*`: Release preparation
- `hotfix/*`: Production hotfixes

## Pull Request Process

1. Fork the repository
2. Create feature branch from `develop`
3. Make changes with tests
4. Run full test suite
5. Update documentation
6. Submit PR to `develop`
5. Pass CI checks
6. Code review
6. Merge after approval

## Testing

### Running Tests
```bash
# All tests
pytest tests/ -v

# Unit tests only
pytest tests/ -m "not integration" -v

# Integration tests
pytest tests/ -m integration -v

# With coverage
pytest tests/ --cov=app --cov-report=html
```

### Writing Tests
- Place tests in `tests/` mirroring `app/` structure
- Use `conftest.py` fixtures
- Follow naming: `test_<module>.py` with `Test<Class>` classes
- Aim for >80% coverage

## Documentation

- Update docstrings for new functions
- Update README for new features
- Add API docs in `/docs`
- Keep CHANGELOG.md updated

## Security

- Never commit secrets
- Use `.env` for local config
- Report vulnerabilities privately
- Run security scans before PR

## Reporting Bugs

Use GitHub Issues with:
- Clear title
- Steps to reproduce
- Expected vs actual behavior
- Environment details
- Logs/screenshots

## Feature Requests

Use GitHub Issues with:
- Clear description
- Use case
- Proposed solution
- Alternatives considered

## License

By contributing, you agree that your contributions will be licensed under the MIT License.