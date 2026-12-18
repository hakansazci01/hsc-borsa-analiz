"""Service Registration & Wiring — Container'e servisleri kaydet.

Bu modül import edildiğinde container'a tüm servisleri kaydeder.
Testlerde `container.override()` ile mock edilebilir.
"""
from __future__ import annotations

from app.core.container import container
from app.core.config import settings
# Type imports for registration
from app.services.data_feeds import DataFeedManager
from app.services.signal_engine import SignalEngine
from app.services.portfolio import PortfolioService
from app.services.optimization import OptimizationService
from app.services.experiment import ExperimentLogService, ExperimentService
from app.services.alarm_service import AlarmService
from app.services.install_bridge import InstallBridgeService, MobileAuthService
from app.core.chart_service import ChartService


def _make_feed_manager():
    from app.services.data_feeds import DataFeedManager
    return DataFeedManager()


def _make_signal_engine():
    from app.services.signal_engine import SignalEngine
    return SignalEngine()


def _make_portfolio_service():
    from app.services.portfolio import PortfolioService
    return PortfolioService()


def _make_optimization_service():
    from app.services.optimization import OptimizationService
    return OptimizationService()


def _make_experiment_log_service():
    from app.services.experiment import ExperimentLogService
    return ExperimentLogService()


def _make_experiment_service():
    from app.services.experiment import ExperimentService
    return ExperimentService()


def _make_alarm_service():
    from app.services.alarm_service import AlarmService
    return AlarmService()


def _make_install_bridge_service():
    from app.services.install_bridge import InstallBridgeService
    return InstallBridgeService()


def _make_mobile_auth_service():
    from app.services.install_bridge import MobileAuthService
    return MobileAuthService()


def _make_chart_service():
    from app.core.chart_service import ChartService
    return ChartService()


# Register all services as singletons
container.register(DataFeedManager, _make_feed_manager)
container.register(SignalEngine, _make_signal_engine)
container.register(PortfolioService, _make_portfolio_service)
container.register(OptimizationService, _make_optimization_service)
container.register(ExperimentLogService, _make_experiment_log_service)
container.register(ExperimentService, _make_experiment_service)
container.register(AlarmService, _make_alarm_service)
container.register(InstallBridgeService, _make_install_bridge_service)
container.register(MobileAuthService, _make_mobile_auth_service)
container.register(ChartService, _make_chart_service)