"""Dependency Injection Container — Tüm servis kayıtları tek yerde.

Kullanım:
    from app.core.container import container
    feed_manager = container.data_feeds()
    signal_engine = container.signal_engine()

Testlerde override:
    container.override(DataFeedManager, mock_feed_manager)
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Callable, Dict, Type, TypeVar, Optional

T = TypeVar("T")


class Container:
    """Lightweight DI container with singleton scope and test overrides."""

    def __init__(self):
        self._factories: Dict[Type, Callable[[], Any]] = {}
        self._singletons: Dict[Type, Any] = {}
        self._overrides: Dict[Type, Any] = {}

    def register(self, interface: Type[T], factory: Callable[[], T], singleton: bool = True) -> None:
        """Register a factory for an interface."""
        self._factories[interface] = factory
        if singleton:
            self._singletons.pop(interface, None)

    def override(self, interface: Type[T], instance: T) -> None:
        """Override for testing (replaces singleton/factory)."""
        self._overrides[interface] = instance
        self._singletons.pop(interface, None)

    def clear_overrides(self) -> None:
        self._overrides.clear()

    def get(self, interface: Type[T]) -> T:
        """Resolve an instance (singleton by default)."""
        # 1. Test override
        if interface in self._overrides:
            return self._overrides[interface]

        # 2. Existing singleton
        if interface in self._singletons:
            return self._singletons[interface]

        # 3. Factory
        if interface not in self._factories:
            raise KeyError(f"No registration for {interface}")

        instance = self._factories[interface]()
        self._singletons[interface] = instance
        return instance

    @contextmanager
    def override_context(self, overrides: Dict[Type, Any]):
        """Context manager for temporary overrides."""
        previous = {k: self._overrides.get(k) for k in overrides}
        self._overrides.update(overrides)
        for k in overrides:
            self._singletons.pop(k, None)
        try:
            yield
        finally:
            for k in overrides:
                self._overrides.pop(k, None)
                self._singletons.pop(k, None)
            for k, v in previous.items():
                if v is not None:
                    self._overrides[k] = v
                else:
                    self._overrides.pop(k, None)

    def reset(self) -> None:
        """Clear all singletons (useful for tests)."""
        self._singletons.clear()


# Global container instance
container = Container()


# Convenience: register with string key for dynamic resolution
def register_service(name: str, factory: Callable, singleton: bool = True) -> None:
    """Register a service by string name (for dynamic lookup)."""
    container._factories[name] = factory
    if singleton:
        container._singletons.pop(name, None)


def get_service(name: str) -> Any:
    """Get service by string name."""
    if name in container._overrides:
        return container._overrides[name]
    if name in container._singletons:
        return container._singletons[name]
    if name in container._factories:
        instance = container._factories[name]()
        container._singletons[name] = instance
        return instance
    raise KeyError(f"No service registered: {name}")