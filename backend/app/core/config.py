# HSC Borsa Analiz - Configuration Management
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env file early so BaseSettings can read it
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8010
    ws_path: str = "/ws/seq"
    cors_origins: List[str] = [
        "http://localhost:8501", "http://127.0.0.1:8501",
        "http://192.168.1.122:8501"]


class DatabaseConfig(BaseModel):
    path: str = "hsc.db"
    echo: bool = False
    # Zaman ölçekli veritabanı / Redis bağlantıları (değerler özetlerde ASLA dönülmez)
    timescale_dsn: str = ""
    redis_url: str = ""


class DataSourceConfig(BaseModel):
    enabled: bool = True
    symbols: List[str] = []
    update_interval_sec: int = 60
    source: str = ""


class SignalEngineConfig(BaseModel):
    enabled: bool = True
    evaluation_interval_sec: int = 30
    strategies: List[Dict[str, Any]] = []


class PortfolioConfig(BaseModel):
    initial_capital_try: float = 100000.0
    maker_fee_bps: int = 10
    taker_fee_bps: int = 20
    max_position_pct: float = 0.20
    max_drawdown_pct: float = 0.15
    risk_per_trade_pct: float = 0.02


class RiskConfig(BaseModel):
    max_daily_drawdown_pct: float = 0.05
    max_portfolio_volatility: float = 0.25
    concentration_limit_hhi: float = 0.25
    correlation_threshold: float = 0.70


class WalkForwardConfig(BaseModel):
    enabled: bool = True
    train_window_days: int = 252
    test_window_days: int = 63
    step_days: int = 21
    min_trades: int = 30


class OptimizationConfig(BaseModel):
    walk_forward: WalkForwardConfig = WalkForwardConfig()
    metrics: List[str] = ["dsr", "pbo", "oos_expectancy"]
    min_dsr: float = 1.0
    max_pbo: float = 0.5


class GoNoGoCriterion(BaseModel):
    name: str
    threshold: float
    weight: float


class GoNoGoConfig(BaseModel):
    enabled: bool = True
    criteria: List[GoNoGoCriterion] = []


class ExperimentConfig(BaseModel):
    auto_run: bool = False
    max_trials_per_experiment: int = 1000
    evidence_retention_days: int = 365


class PerformanceBudgetConfig(BaseModel):
    verify_budget_seconds: int = 300
    render_budget_seconds: int = 60
    pytest_count_target: int = 100


class GlobalMarketsConfig(BaseModel):
    enabled: bool = True
    update_interval_sec: int = 300
    regions: List[str] = ["US", "EU", "ASIA", "EMERGING"]


class InstallBridgeConfig(BaseModel):
    token_ttl_seconds: int = 300
    max_active_tokens: int = 10
    sms_gateway: str = "manual"


class MobileAuthConfig(BaseModel):
    token_ttl_hours: int = 24
    max_failed_attempts: int = 5
    lockout_minutes: int = 15


class LoggingConfig(BaseModel):
    level: str = "INFO"
    format: str = "json"
    file: str = "logs/hsc.log"
    rotation: str = "1 day"
    retention: str = "30 days"


class PrometheusConfig(BaseModel):
    enabled: bool = True
    port: int = 9090


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        nested_model_default_partial_update=True,
    )

    # API Keys from environment
    TWELVE_DATA_API_KEY: str = ""
    ALPHAVANTAGE_API_KEY: str = ""

    server: ServerConfig = ServerConfig()
    database: DatabaseConfig = DatabaseConfig()
    data_sources: Dict[str, DataSourceConfig] = {}
    signal_engine: SignalEngineConfig = SignalEngineConfig()
    portfolio: PortfolioConfig = PortfolioConfig()
    risk: RiskConfig = RiskConfig()
    optimization: OptimizationConfig = OptimizationConfig()
    go_no_go: GoNoGoConfig = GoNoGoConfig()
    experiment: ExperimentConfig = ExperimentConfig()
    performance_budget: PerformanceBudgetConfig = PerformanceBudgetConfig()
    global_markets: GlobalMarketsConfig = GlobalMarketsConfig()
    install_bridge: InstallBridgeConfig = InstallBridgeConfig()
    mobile_auth: MobileAuthConfig = MobileAuthConfig()
    logging: LoggingConfig = LoggingConfig()
    prometheus: PrometheusConfig = PrometheusConfig()


def get_settings() -> Settings:
    """Load settings from config.yaml with environment variable overrides.

    Not: ``lru_cache`` YOK — ortam değişkenleri (TIMESCALE_DSN/REDIS_URL)
    çalışma anında da etkili olmalı; modül düzeyi ``settings`` tek çağrı yapar.
    """
    config_path = Path(__file__).parent.parent.parent / "config.yaml"
    local_config_path = Path(__file__).parent.parent.parent / "config.local.yaml"

    config_data: Dict[str, Any] = {}

    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config_data = yaml.safe_load(f) or {}

    if local_config_path.exists():
        with open(local_config_path, "r", encoding="utf-8") as f:
            local_data = yaml.safe_load(f) or {}
            config_data = _deep_merge(config_data, local_data)

    loaded = Settings(**config_data)
    import os

    dsn = str(os.getenv("TIMESCALE_DSN") or "").strip()
    if dsn:
        loaded.database.timescale_dsn = dsn
    redis = str(os.getenv("REDIS_URL") or "").strip()
    if redis:
        loaded.database.redis_url = redis

    # Forex API keys from environment (override config.yaml)
    twelve_key = str(os.getenv("TWELVE_DATA_API_KEY") or "").strip()
    if twelve_key:
        loaded.TWELVE_DATA_API_KEY = twelve_key
    alpha_key = str(os.getenv("ALPHAVANTAGE_API_KEY") or "").strip()
    if alpha_key:
        loaded.ALPHAVANTAGE_API_KEY = alpha_key

    return loaded


def safe_summary(s: Settings) -> Dict[str, Any]:
    """Sır İÇERMEYEN yapılandırma özeti (bağlantı değerleri asla dönülmez)."""
    return {
        "timescale_configured": bool(getattr(s.database, "timescale_dsn", "")),
        "redis_configured": bool(getattr(s.database, "redis_url", "")),
        "paper_only": True,
        "live_allowed": False,
    }


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge two dictionaries."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


settings = get_settings()