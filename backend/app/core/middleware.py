"""Middleware Stack — Structured logging, error handling, security headers.

Tüm middleware'ler container-aware ve test-overridable.
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Callable, Awaitable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.config import settings
from app.core.security import SECURITY_HEADERS


# Structured logging setup
def get_logger(name: str) -> logging.Logger:
    """Get logger with structured formatting."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '{"time": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "message": "%(message)s"}'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, settings.logging.level))
    return logger


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all requests with structured JSON output."""

    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.logger = get_logger("request")

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = str(uuid.uuid4())[:8]
        start = time.time()

        # Add request ID to state for downstream use
        request.state.request_id = request_id

        # Log request
        self.logger.info(
            f'request_start | id={request_id} | method={request.method} | path={request.url.path} | '
            f'client={request.client.host if request.client else "unknown"}'
        )

        try:
            response = await call_next(request)
        except Exception as e:
            duration = time.time() - start
            self.logger.error(
                f'request_error | id={request_id} | method={request.method} | path={request.url.path} | '
                f'duration_ms={duration*1000:.1f} | error={type(e).__name__}: {e}'
            )
            raise

        duration = time.time() - start
        self.logger.info(
            f'request_end | id={request_id} | method={request.method} | path={request.url.path} | '
            f'status={response.status_code} | duration_ms={duration*1000:.1f}'
        )

        # Add timing header
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-MS"] = f"{duration*1000:.1f}"

        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply security headers to all responses."""

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            # Rota bazlı daha sıkı başlığı (ör. /install DENY/frame-ancestors none)
            # ezme; yoksa varsayılan politikayı uygula.
            response.headers.setdefault(header, value)
        return response


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Global error handler with structured error responses."""

    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self.logger = get_logger("error")

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        try:
            return await call_next(request)
        except Exception as e:
            request_id = getattr(request.state, "request_id", str(uuid.uuid4())[:8])
            self.logger.error(
                f'unhandled_error | id={request_id} | path={request.url.path} | '
                f'error={type(e).__name__}: {e}',
                exc_info=True
            )
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "error": "internal_server_error",
                    "request_id": request_id,
                    "message": "Internal server error" if settings.server.host != "localhost" else str(e)
                }
            )


def setup_middleware(app):
    """Configure all middleware in correct order (outermost first)."""
    # Order matters: first added = outermost
    app.add_middleware(ErrorHandlingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)