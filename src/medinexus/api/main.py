"""MediNexus AI FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp

from medinexus.api.error_handlers import register_error_handlers
from medinexus.api.middleware.body_limit import RequestBodyLimitMiddleware
from medinexus.api.middleware.concurrency_limit import ConcurrencyLimitMiddleware
from medinexus.api.middleware.rate_limit import RateLimitMiddleware
from medinexus.api.middleware.request_context import RequestContextMiddleware
from medinexus.api.middleware.request_logging import RequestLoggingMiddleware
from medinexus.api.middleware.request_timeout import RequestTimeoutMiddleware
from medinexus.api.middleware.security_headers import SecurityHeadersMiddleware
from medinexus.api.routes.health import health_router, status_router
from medinexus.core.config import Settings, get_settings
from medinexus.core.logging import configure_logging, get_logger
from medinexus.core.rate_limiter import SlidingWindowRateLimiter

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown."""

    configure_logging(settings=application.state.settings)

    logger.info(
        "Application started",
        extra={"event": "application_started"},
    )

    try:
        yield
    finally:
        logger.info(
            "Application stopped",
            extra={"event": "application_stopped"},
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the inner FastAPI application."""

    config = settings if settings is not None else get_settings()
    is_development = config.app_env == "development"

    application = FastAPI(
        title=config.app_name,
        version=config.app_version,
        description="Hospital administrative intelligence API.",
        debug=False,
        docs_url="/docs" if is_development else None,
        redoc_url=None,
        openapi_url="/openapi.json" if is_development else None,
        lifespan=lifespan,
    )

    application.state.settings = config

    register_error_handlers(application)

    application.include_router(health_router)

    application.include_router(
        status_router,
        prefix=config.api_v1_prefix,
    )

    return application


def wrap_application(application: FastAPI) -> ASGIApp:
    """Apply security, resource protection and observability middleware."""

    config: Settings = application.state.settings

    secured_app: ASGIApp = RequestBodyLimitMiddleware(
        application,
        max_body_bytes=config.max_request_body_bytes,
    )

    secured_app = RequestTimeoutMiddleware(
        secured_app,
        timeout_seconds=config.request_timeout_seconds,
    )

    secured_app = ConcurrencyLimitMiddleware(
        secured_app,
        max_concurrent_requests=config.max_concurrent_requests,
    )

    rate_limiter = SlidingWindowRateLimiter(
        max_requests=config.rate_limit_requests,
        window_seconds=config.rate_limit_window_seconds,
        max_clients=config.rate_limit_max_clients,
    )

    secured_app = RateLimitMiddleware(
        secured_app,
        limiter=rate_limiter,
    )

    secured_app = CORSMiddleware(
        secured_app,
        allow_origins=config.cors_allowed_origins,
        allow_methods=config.cors_allowed_methods,
        allow_headers=config.cors_allowed_headers,
        allow_credentials=config.cors_allow_credentials,
        expose_headers=["X-Request-ID", "Retry-After"],
        max_age=600,
    )

    secured_app = TrustedHostMiddleware(
        secured_app,
        allowed_hosts=config.trusted_hosts,
        www_redirect=False,
    )

    secured_app = SecurityHeadersMiddleware(
        secured_app,
        development=config.app_env == "development",
    )

    secured_app = RequestLoggingMiddleware(secured_app)
    secured_app = RequestContextMiddleware(secured_app)

    return secured_app


fastapi_app = create_app()
app = wrap_application(fastapi_app)
